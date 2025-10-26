from flask import Blueprint, render_template, request, redirect, url_for, jsonify, Response, flash, abort, make_response
from datetime import datetime, timedelta
from flask_login import login_required, current_user
from io import StringIO
import csv
import base64
import struct
import hashlib
import hmac
import time
import secrets
from collections import defaultdict
from typing import Any, Dict, Iterable, List, Optional, Tuple
from werkzeug.security import generate_password_hash
from app import db
from app.models import (
    Transaction,
    User,
    Wallet,
    Goal,
    GoalTransfer,
    GoalArchive,
    GoalRule,
    InvestmentAsset,
    InvestmentPosition,
    InvestmentTransaction,
    InvestmentPrice,
    PortfolioSnapshot,
    RecurringTransaction,
    CategoryBudget,
    ExchangeRate,
    UserPreference,
    Notification,
    NotificationPreference,
    LinkedAccount,
    LinkedTransaction,
    UserSecuritySetting,
    SharedAccess,
    ApiToken,
)

main = Blueprint('main', __name__)


def _adjust_wallet_balance(wallet: Wallet | None, transaction_type: str, amount: float, direction: int = 1) -> None:
    if not wallet:
        return
    sign = 1 if transaction_type == 'Gelir' else -1
    wallet.balance = (wallet.balance or 0) + direction * sign * amount


def _adjust_wallet_for_investment_transaction(wallet: Wallet | None, transaction: InvestmentTransaction, direction: int = 1) -> None:
    if not wallet:
        return
    if transaction.action == 'BUY':
        wallet.balance = (wallet.balance or 0) - direction * transaction.total_amount
    else:
        wallet.balance = (wallet.balance or 0) + direction * transaction.total_amount


def _recalculate_position(position: InvestmentPosition | None) -> None:
    if not position:
        return

    transactions = (InvestmentTransaction.query
                    .filter_by(position_id=position.id)
                    .order_by(InvestmentTransaction.executed_at.asc(), InvestmentTransaction.id.asc())
                    .all())

    quantity = 0.0
    total_cost = 0.0
    average_price = 0.0

    for tx in transactions:
        if tx.action == 'BUY':
            total_cost += tx.quantity * tx.price
            quantity += tx.quantity
            average_price = total_cost / quantity if quantity else 0.0
        else:
            sell_qty = min(tx.quantity, quantity)
            if sell_qty <= 0:
                continue
            total_cost -= average_price * sell_qty
            quantity -= sell_qty
            if quantity <= 0:
                quantity = 0.0
                total_cost = 0.0
                average_price = 0.0
            else:
                average_price = total_cost / quantity if quantity else 0.0

    position.quantity = quantity
    position.average_price = average_price


def _get_user_preference():
    pref = UserPreference.query.filter_by(user_id=current_user.id).first()
    if not pref:
        pref = UserPreference(user_id=current_user.id)
        db.session.add(pref)
        db.session.commit()
    return pref


def _get_rate_map() -> Dict[Tuple[str, str], float]:
    rate_map: Dict[Tuple[str, str], float] = {}
    for rate in ExchangeRate.query.all():
        rate_map[(rate.base_currency.upper(), rate.quote_currency.upper())] = rate.rate
    return rate_map


def _convert_currency(amount: float, from_currency: str, to_currency: str, rates: Dict[Tuple[str, str], float] | None = None) -> float:
    if amount is None:
        return 0.0
    from_code = (from_currency or 'TRY').upper()
    to_code = (to_currency or 'TRY').upper()
    if from_code == to_code:
        return amount
    rates = rates or _get_rate_map()
    direct = rates.get((from_code, to_code))
    if direct:
        return amount * direct
    inverse = rates.get((to_code, from_code))
    if inverse:
        return amount / inverse
    return amount


def _accessible_user_ids(include_self: bool = True) -> List[int]:
    ids: List[int] = []
    if include_self:
        ids.append(current_user.id)
    shares = SharedAccess.query.filter_by(member_id=current_user.id).all()
    for share in shares:
        if share.owner_id not in ids:
            ids.append(share.owner_id)
    return ids


def _get_notification_pref(user_id: Optional[int] = None) -> NotificationPreference:
    user_id = user_id or current_user.id
    pref = NotificationPreference.query.filter_by(user_id=user_id).first()
    if not pref:
        pref = NotificationPreference(user_id=user_id)
        db.session.add(pref)
        db.session.commit()
    return pref


def _create_notification(
    title: str,
    message: str,
    level: str = 'info',
    *,
    user_id: Optional[int] = None,
    dedupe_key: Optional[str] = None,
) -> Optional[Notification]:
    user_id = user_id or current_user.id
    if not user_id:
        return None

    _get_notification_pref(user_id)

    query = Notification.query.filter_by(user_id=user_id)
    if dedupe_key:
        query = query.filter_by(dedupe_key=dedupe_key)
        existing = query.order_by(Notification.created_at.desc()).first()
        if existing and (datetime.utcnow() - existing.created_at) < timedelta(hours=6):
            return existing

    notification = Notification(
        user_id=user_id,
        title=title,
        message=message,
        level=level,
        dedupe_key=dedupe_key,
    )
    db.session.add(notification)
    db.session.commit()
    return notification


def _ensure_security_setting(user_id: Optional[int] = None) -> UserSecuritySetting:
    user_id = user_id or current_user.id
    setting = UserSecuritySetting.query.filter_by(user_id=user_id).first()
    if not setting:
        setting = UserSecuritySetting(user_id=user_id)
        db.session.add(setting)
        db.session.commit()
    return setting


def _generate_backup_codes(count: int = 6) -> List[str]:
    return [secrets.token_hex(3) for _ in range(count)]


def _generate_totp(secret: str, for_time: Optional[int] = None, interval: int = 30) -> str:
    if not secret:
        return ''
    for_time = for_time or int(time.time())
    counter = int(for_time / interval)
    padding = '=' * ((8 - len(secret) % 8) % 8)
    try:
        key = base64.b32decode((secret + padding).upper())
    except Exception:
        return ''
    msg = struct.pack('>Q', counter)
    digest = hmac.new(key, msg, hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    code = (struct.unpack('>I', digest[offset:offset + 4])[0] & 0x7fffffff) % 1000000
    return f"{code:06d}"


def _verify_totp(secret: str, code: str, interval: int = 30) -> bool:
    if not secret or not code:
        return False
    code = code.strip()
    now = int(time.time())
    for offset in (-interval, 0, interval):
        expected = _generate_totp(secret, for_time=now + offset, interval=interval)
        if expected == code:
            return True
    return False


def _generate_cashflow_forecast(transactions: Iterable[Transaction], base_currency: str) -> Dict[str, Any]:
    rates = _get_rate_map()
    horizon_days = 30
    now = datetime.utcnow()
    start = now - timedelta(days=90)
    income_total = 0.0
    expense_total = 0.0
    category_map: Dict[str, float] = defaultdict(float)
    income_category: Dict[str, float] = defaultdict(float)

    for tx in transactions:
        if tx.date < start:
            continue
        wallet_currency = tx.wallet.currency if tx.wallet else base_currency
        amount = _convert_currency(tx.amount, wallet_currency, base_currency, rates)
        if tx.type == 'Gelir':
            income_total += amount
            income_category[tx.category] += amount
        else:
            expense_total += amount
            category_map[tx.category] += amount

    day_count = max((now - start).days, 1)
    daily_income = income_total / day_count
    daily_expense = expense_total / day_count
    forecast_income = daily_income * horizon_days
    forecast_expense = daily_expense * horizon_days

    return {
        'horizon_days': horizon_days,
        'daily_income': daily_income,
        'daily_expense': daily_expense,
        'forecast_income': forecast_income,
        'forecast_expense': forecast_expense,
        'forecast_balance': forecast_income - forecast_expense,
        'top_expense_categories': sorted(category_map.items(), key=lambda x: x[1], reverse=True)[:5],
        'top_income_sources': sorted(income_category.items(), key=lambda x: x[1], reverse=True)[:5],
    }


def _project_goal_progress(goals: Iterable[Goal], net_daily_saving: float) -> List[dict]:
    projections: List[dict] = []
    for goal in goals:
        remaining = max(goal.target_amount - (goal.current_amount or 0), 0)
        days_needed = None
        if net_daily_saving > 0:
            days_needed = remaining / net_daily_saving if remaining else 0
        projections.append({
            'goal': goal,
            'remaining': remaining,
            'estimated_days': days_needed,
        })
    return projections


def _shared_summary(owner_id: int, base_currency: str) -> Dict[str, Any]:
    rates = _get_rate_map()
    transactions = (Transaction.query
                    .filter_by(user_id=owner_id)
                    .order_by(Transaction.date.desc())
                    .all())
    income = 0.0
    expense = 0.0
    for tx in transactions:
        wallet_currency = tx.wallet.currency if tx.wallet else base_currency
        amount = _convert_currency(tx.amount, wallet_currency, base_currency, rates)
        if tx.type == 'Gelir':
            income += amount
        else:
            expense += amount

    goals = Goal.query.filter_by(user_id=owner_id).all()
    wallets = Wallet.query.filter_by(user_id=owner_id).all()
    return {
        'income': income,
        'expense': expense,
        'balance': income - expense,
        'transaction_count': len(transactions),
        'goal_count': len(goals),
        'wallet_count': len(wallets),
    }


def _apply_goal_rules(transaction: Transaction) -> None:
    if transaction.type != 'Gelir':
        return
    rules = GoalRule.query.filter_by(user_id=current_user.id, is_active=True).all()
    for rule in rules:
        goal = rule.goal
        if not goal:
            continue
        if rule.source_type and rule.source_type != transaction.type:
            continue
        amount = transaction.amount * (rule.percentage / 100.0)
        if amount <= 0:
            continue
        target_wallet = rule.wallet
        source_wallet = transaction.wallet
        goal.current_amount = (goal.current_amount or 0) + amount
        transfer_wallet_id = None
        if source_wallet:
            transfer_wallet_id = source_wallet.id
        elif target_wallet:
            transfer_wallet_id = target_wallet.id

        transfer = GoalTransfer(
            goal_id=goal.id,
            amount=amount,
            note=rule.note or f"Otomatik aktarım - işlem #{transaction.id}",
            wallet_id=transfer_wallet_id
        )
        db.session.add(transfer)
        if target_wallet:
            target_wallet.balance = (target_wallet.balance or 0) + amount
            if source_wallet and source_wallet.id != target_wallet.id:
                source_wallet.balance = (source_wallet.balance or 0) - amount
        elif source_wallet:
            source_wallet.balance = (source_wallet.balance or 0) - amount

        currency = transaction.wallet.currency if transaction.wallet else _get_user_preference().base_currency

        _create_notification(
            'Hedef Otomatik Aktarımı',
            f"{goal.name} hedefine {amount:.2f} {currency} aktarıldı.",
            dedupe_key=f"goal-rule-{goal.id}"
        )


def _generate_recurring_transactions() -> None:
    now = datetime.utcnow()
    recurring_items = (RecurringTransaction.query
                       .filter_by(user_id=current_user.id, is_active=True)
                       .all())
    for item in recurring_items:
        while item.is_active and item.next_run and item.next_run <= now:
            wallet = item.wallet
            transaction = Transaction(
                user_id=current_user.id,
                wallet_id=wallet.id if wallet else None,
                type=item.type,
                category=item.category,
                amount=item.amount,
                note=f"{item.note or 'Otomatik işlem'} (Tekrarlayan)"
            )
            db.session.add(transaction)
            _adjust_wallet_balance(wallet, transaction.type, transaction.amount, direction=1)
            db.session.flush()
            _apply_goal_rules(transaction)
            item.last_generated = datetime.utcnow()
            item.schedule_next()
            _create_notification(
                'Tekrarlayan İşlem Gerçekleşti',
                f"{item.category} kategorisinden {transaction.amount:.2f} {wallet.currency if wallet else ''} tutarında işlem oluşturuldu.",
                dedupe_key=f"recurring-{item.id}"
            )
    db.session.commit()


def _calculate_budget_usage(transactions: Iterable[Transaction], budgets: Iterable[CategoryBudget], base_currency: str) -> List[dict]:
    rates = _get_rate_map()
    now = datetime.utcnow()
    result = []
    transactions = list(transactions)

    for budget in budgets:
        if not budget.is_active:
            continue

        if budget.period == 'haftalik':
            period_start = now - timedelta(days=7)
        elif budget.period == 'yillik':
            period_start = datetime(now.year, 1, 1)
        else:  # aylik varsayılan
            period_start = datetime(now.year, now.month, 1)

        spent = 0.0
        for t in transactions:
            if t.type != 'Gider' or t.category != budget.category:
                continue
            if t.date < period_start:
                continue
            currency = t.wallet.currency if t.wallet else base_currency
            spent += _convert_currency(t.amount, currency, base_currency, rates)

        converted_limit = _convert_currency(budget.limit_amount, budget.currency, base_currency, rates)
        ratio = spent / converted_limit if converted_limit else 0
        result.append({
            'model': budget,
            'spent': spent,
            'converted_limit': converted_limit,
            'ratio': ratio,
            'warning': ratio >= budget.warning_threshold,
            'over': spent > converted_limit,
        })
    result_sorted = sorted(result, key=lambda x: x['ratio'], reverse=True)
    _process_budget_notifications(result_sorted, base_currency)
    return result_sorted


def _process_budget_notifications(usage_items: Iterable[dict], base_currency: str) -> None:
    pref = _get_notification_pref()
    threshold = pref.budget_threshold or 0.8
    for item in usage_items:
        model: CategoryBudget = item['model']
        ratio = item.get('ratio', 0)
        if ratio >= threshold:
            percent = min(ratio * 100, 999)
            _create_notification(
                'Bütçe Uyarısı',
                f"{model.category} kategorisindeki harcamalar %{percent:.1f} seviyesine ulaştı.",
                level='warning',
                dedupe_key=f"budget-{model.id}-{model.period}"
            )


def _build_portfolio_metrics(base_currency: str, *, store_snapshot: bool = True) -> dict:
    rates = _get_rate_map()
    positions = InvestmentPosition.query.filter_by(user_id=current_user.id).all()
    total_cost = 0.0
    total_value = 0.0
    per_asset: List[dict] = []
    for position in positions:
        asset = position.asset
        if not asset:
            continue
        latest_price = asset.latest_price_value() or 0.0
        cost_local = position.quantity * position.average_price
        value_local = position.quantity * latest_price
        cost_base = _convert_currency(cost_local, asset.currency, base_currency, rates)
        value_base = _convert_currency(value_local, asset.currency, base_currency, rates)
        total_cost += cost_base
        total_value += value_base
        per_asset.append({
            'asset': asset,
            'position': position,
            'latest_price': latest_price,
            'value_base': value_base,
            'cost_base': cost_base,
            'pnl': value_base - cost_base,
        })

    if store_snapshot:
        last_snapshot = (PortfolioSnapshot.query
                         .filter_by(user_id=current_user.id)
                         .order_by(PortfolioSnapshot.created_at.desc())
                         .first())

        should_store = (
            last_snapshot is None
            or abs(last_snapshot.total_value - total_value) > 1
            or (datetime.utcnow() - last_snapshot.created_at) > timedelta(hours=6)
        )

        if should_store:
            snapshot = PortfolioSnapshot(
                user_id=current_user.id,
                total_cost=total_cost,
                total_value=total_value,
                unrealized_gain=total_value - total_cost,
                base_currency=base_currency
            )
            db.session.add(snapshot)
            db.session.commit()

    return {
        'total_cost': total_cost,
        'total_value': total_value,
        'unrealized_gain': total_value - total_cost,
        'per_asset': per_asset,
    }

@main.app_context_processor
def inject_now():
    return {'now': datetime.now}

# === Ana Sayfa ===
@main.route('/')
@login_required
def index():
    _generate_recurring_transactions()
    pref = _get_user_preference()
    base_currency = pref.base_currency

    transactions = (Transaction.query
                    .filter_by(user_id=current_user.id)
                    .order_by(Transaction.date.desc())
                    .all())

    rates = _get_rate_map()
    total_income = 0.0
    total_expense = 0.0
    for t in transactions:
        wallet_currency = t.wallet.currency if t.wallet else base_currency
        amount_base = _convert_currency(t.amount, wallet_currency, base_currency, rates)
        if t.type == 'Gelir':
            total_income += amount_base
        else:
            total_expense += amount_base
    balance = total_income - total_expense
    goals = (Goal.query
             .filter_by(user_id=current_user.id)
             .order_by(Goal.id.desc())
             .all())
    wallets = Wallet.query.filter_by(user_id=current_user.id).all()

    investment_metrics = _build_portfolio_metrics(base_currency)

    active_budgets = CategoryBudget.query.filter_by(user_id=current_user.id).all()
    budget_usage = _calculate_budget_usage(transactions, active_budgets, base_currency)

    recurring = (RecurringTransaction.query
                 .filter_by(user_id=current_user.id)
                 .order_by(RecurringTransaction.next_run.asc())
                 .limit(5)
                 .all())

    return render_template('index.html',
                           transactions=transactions,
                           total_income=total_income,
                           total_expense=total_expense,
                           balance=balance,
                           goals=goals,
                           wallets=wallets,
                           base_currency=base_currency,
                           budget_usage=budget_usage,
                           recurring=recurring,
                           investment_metrics=investment_metrics)


# === Yatırım Yönetimi ===
@main.route('/yatirimlar', methods=['GET', 'POST'])
@login_required
def yatirimlar():
    pref = _get_user_preference()
    wallets = Wallet.query.filter_by(user_id=current_user.id).all()
    assets = (InvestmentAsset.query
              .filter_by(user_id=current_user.id)
              .order_by(InvestmentAsset.symbol.asc())
              .all())

    if request.method == 'POST':
        form_type = request.form.get('form_type')
        try:
            if form_type == 'asset':
                symbol = request.form['symbol'].upper().strip()
                name = request.form['name'].strip()
                category = request.form.get('category', '').strip() or None
                currency = request.form.get('currency', 'TRY').strip() or 'TRY'
                asset = InvestmentAsset(
                    user_id=current_user.id,
                    symbol=symbol,
                    name=name,
                    category=category,
                    currency=currency
                )
                db.session.add(asset)
                db.session.commit()
                flash('Yeni yatırım varlığı oluşturuldu.', 'success')

            elif form_type == 'position':
                asset_id = int(request.form['asset_id'])
                quantity = float(request.form.get('quantity', 0) or 0)
                average_price = float(request.form.get('average_price', 0) or 0)
                wallet_id = request.form.get('wallet_id')

                asset = InvestmentAsset.query.filter_by(id=asset_id, user_id=current_user.id).first_or_404()
                position = InvestmentPosition(
                    user_id=current_user.id,
                    asset_id=asset.id,
                    quantity=quantity,
                    average_price=average_price,
                    wallet_id=int(wallet_id) if wallet_id else None
                )
                db.session.add(position)

                if wallet_id and quantity and average_price:
                    wallet = Wallet.query.filter_by(id=int(wallet_id), user_id=current_user.id).first()
                    if wallet:
                        wallet.balance -= quantity * average_price

                db.session.commit()
                flash('Yeni yatırım pozisyonu eklendi.', 'success')

            elif form_type == 'price':
                asset_id = int(request.form['asset_id'])
                price = float(request.form['price'])
                recorded_at_str = request.form.get('recorded_at')
                source = request.form.get('source', '').strip() or None

                InvestmentAsset.query.filter_by(id=asset_id, user_id=current_user.id).first_or_404()

                recorded_at = datetime.strptime(recorded_at_str, '%Y-%m-%dT%H:%M') if recorded_at_str else datetime.utcnow()
                price_entry = InvestmentPrice(
                    asset_id=asset_id,
                    price=price,
                    source=source,
                    recorded_at=recorded_at
                )
                db.session.add(price_entry)
                db.session.commit()
                flash('Fiyat güncellemesi kaydedildi.', 'success')

            elif form_type == 'transaction':
                position_id = int(request.form['position_id'])
                action = request.form['action']
                quantity = float(request.form['quantity'])
                price = float(request.form['price'])
                executed_at_str = request.form.get('executed_at')
                note = request.form.get('note', '').strip() or None

                position = InvestmentPosition.query.filter_by(id=position_id, user_id=current_user.id).first_or_404()
                wallet = None
                if position.wallet_id:
                    wallet = Wallet.query.filter_by(id=position.wallet_id, user_id=current_user.id).first()

                if action == 'SELL' and quantity > position.quantity:
                    flash('Satış miktarı mevcut pozisyon adedinden fazla olamaz.', 'warning')
                    return redirect(url_for('main.yatirimlar'))

                executed_at = datetime.strptime(executed_at_str, '%Y-%m-%dT%H:%M') if executed_at_str else datetime.utcnow()
                total_amount = price * quantity

                transaction = InvestmentTransaction(
                    user_id=current_user.id,
                    position_id=position.id,
                    action=action,
                    quantity=quantity,
                    price=price,
                    total_amount=total_amount,
                    executed_at=executed_at,
                    note=note
                )
                db.session.add(transaction)

                if action == 'BUY':
                    existing_cost = position.average_price * position.quantity
                    new_quantity = position.quantity + quantity
                    position.quantity = new_quantity
                    position.average_price = (existing_cost + total_amount) / new_quantity if new_quantity else 0
                    if wallet:
                        wallet.balance -= total_amount
                else:  # SELL
                    position.quantity -= quantity
                    if position.quantity <= 0:
                        position.quantity = 0
                        position.average_price = 0
                    if wallet:
                        wallet.balance += total_amount

                db.session.commit()
                flash('Yatırım işlemi kaydedildi.', 'success')

        except Exception:
            db.session.rollback()
            flash('İşlem sırasında bir hata oluştu.', 'danger')

        return redirect(url_for('main.yatirimlar'))

    positions = (InvestmentPosition.query
                 .filter_by(user_id=current_user.id)
                 .order_by(InvestmentPosition.created_at.desc())
                 .all())

    investment_transactions = (InvestmentTransaction.query
                               .filter_by(user_id=current_user.id)
                               .order_by(InvestmentTransaction.executed_at.desc(), InvestmentTransaction.id.desc())
                               .all())

    position_rows = []
    total_cost = 0.0
    total_value = 0.0
    rates = _get_rate_map()
    for position in positions:
        asset = position.asset
        latest_price = asset.latest_price_value() if asset else None
        market_value = (latest_price or 0.0) * position.quantity
        cost = position.quantity * position.average_price
        cost_base = _convert_currency(cost, asset.currency if asset else 'TRY', pref.base_currency, rates)
        value_base = _convert_currency(market_value, asset.currency if asset else 'TRY', pref.base_currency, rates)
        total_cost += cost_base
        total_value += value_base
        position_rows.append({
            'position': position,
            'asset': asset,
            'latest_price': latest_price,
            'market_value': market_value,
            'cost': cost,
            'pnl': market_value - cost,
            'market_value_base': value_base,
            'cost_base': cost_base,
            'pnl_base': value_base - cost_base
        })

    total_gain = total_value - total_cost

    metrics = _build_portfolio_metrics(pref.base_currency, store_snapshot=False)

    return render_template(
        'yatirimlar.html',
        assets=assets,
        wallets=wallets,
        positions=position_rows,
        raw_positions=positions,
        investment_transactions=investment_transactions,
        total_value=total_value,
        total_cost=total_cost,
        total_gain=total_gain,
        base_currency=pref.base_currency,
        metrics=metrics
    )


@main.route('/yatirim/varlik/<int:asset_id>/update', methods=['POST'])
@login_required
def yatirim_varlik_guncelle(asset_id: int):
    asset = InvestmentAsset.query.filter_by(id=asset_id, user_id=current_user.id).first_or_404()
    asset.symbol = request.form['symbol'].upper().strip()
    asset.name = request.form['name'].strip()
    asset.category = request.form.get('category', '').strip() or None
    asset.currency = request.form.get('currency', asset.currency).strip() or asset.currency
    db.session.commit()
    flash('Varlık güncellendi.', 'success')
    return redirect(url_for('main.yatirimlar'))


@main.route('/yatirim/varlik/<int:asset_id>/delete', methods=['POST'])
@login_required
def yatirim_varlik_sil(asset_id: int):
    asset = InvestmentAsset.query.filter_by(id=asset_id, user_id=current_user.id).first_or_404()

    for position in list(asset.positions):
        wallet = position.wallet
        for tx in list(position.transactions):
            _adjust_wallet_for_investment_transaction(wallet, tx, direction=-1)
        db.session.delete(position)

    db.session.delete(asset)
    db.session.commit()
    flash('Varlık silindi.', 'info')
    return redirect(url_for('main.yatirimlar'))


@main.route('/yatirim/pozisyon/<int:position_id>/update', methods=['POST'])
@login_required
def yatirim_pozisyon_guncelle(position_id: int):
    position = InvestmentPosition.query.filter_by(id=position_id, user_id=current_user.id).first_or_404()

    new_asset_id = int(request.form['asset_id'])
    new_quantity = float(request.form['quantity'])
    new_average_price = float(request.form['average_price'])
    new_wallet_id = request.form.get('wallet_id')

    new_asset = InvestmentAsset.query.filter_by(id=new_asset_id, user_id=current_user.id).first_or_404()

    old_wallet = position.wallet
    new_wallet = None
    if new_wallet_id:
        new_wallet = Wallet.query.filter_by(id=int(new_wallet_id), user_id=current_user.id).first_or_404()

    if old_wallet != new_wallet:
        for tx in position.transactions:
            _adjust_wallet_for_investment_transaction(old_wallet, tx, direction=-1)
            _adjust_wallet_for_investment_transaction(new_wallet, tx, direction=1)

    position.asset = new_asset
    position.quantity = new_quantity
    position.average_price = new_average_price
    position.wallet = new_wallet

    db.session.commit()
    flash('Pozisyon güncellendi.', 'success')
    return redirect(url_for('main.yatirimlar'))


@main.route('/yatirim/pozisyon/<int:position_id>/delete', methods=['POST'])
@login_required
def yatirim_pozisyon_sil(position_id: int):
    position = InvestmentPosition.query.filter_by(id=position_id, user_id=current_user.id).first_or_404()
    wallet = position.wallet
    for tx in list(position.transactions):
        _adjust_wallet_for_investment_transaction(wallet, tx, direction=-1)
    db.session.delete(position)
    db.session.commit()
    flash('Pozisyon silindi.', 'info')
    return redirect(url_for('main.yatirimlar'))


@main.route('/yatirim/islem/<int:transaction_id>/update', methods=['POST'])
@login_required
def yatirim_islem_guncelle(transaction_id: int):
    investment_transaction = (InvestmentTransaction.query
                               .filter_by(id=transaction_id, user_id=current_user.id)
                               .first_or_404())

    old_position = investment_transaction.position
    old_wallet = old_position.wallet if old_position else None
    _adjust_wallet_for_investment_transaction(old_wallet, investment_transaction, direction=-1)

    new_position_id = int(request.form['position_id'])
    new_action = request.form['action']
    new_quantity = float(request.form['quantity'])
    new_price = float(request.form['price'])
    executed_at_str = request.form.get('executed_at')
    new_note = request.form.get('note', '').strip() or None

    new_position = InvestmentPosition.query.filter_by(id=new_position_id, user_id=current_user.id).first_or_404()

    investment_transaction.position = new_position
    investment_transaction.action = new_action
    investment_transaction.quantity = new_quantity
    investment_transaction.price = new_price
    investment_transaction.total_amount = new_price * new_quantity
    if executed_at_str:
        investment_transaction.executed_at = datetime.strptime(executed_at_str, '%Y-%m-%dT%H:%M')
    investment_transaction.note = new_note

    new_wallet = new_position.wallet
    _adjust_wallet_for_investment_transaction(new_wallet, investment_transaction, direction=1)

    db.session.flush()
    _recalculate_position(old_position)
    if new_position.id != (old_position.id if old_position else None):
        _recalculate_position(new_position)
    db.session.commit()
    flash('Yatırım işlemi güncellendi.', 'success')
    return redirect(url_for('main.yatirimlar'))


@main.route('/yatirim/islem/<int:transaction_id>/delete', methods=['POST'])
@login_required
def yatirim_islem_sil(transaction_id: int):
    investment_transaction = (InvestmentTransaction.query
                               .filter_by(id=transaction_id, user_id=current_user.id)
                               .first_or_404())

    position = investment_transaction.position
    wallet = position.wallet if position else None
    _adjust_wallet_for_investment_transaction(wallet, investment_transaction, direction=-1)

    db.session.delete(investment_transaction)
    db.session.flush()
    _recalculate_position(position)
    db.session.commit()
    flash('Yatırım işlemi silindi.', 'info')
    return redirect(url_for('main.yatirimlar'))

# === Grafikler ===
@main.route('/grafikler')
@login_required
def grafikler():
    transactions = Transaction.query.filter_by(user_id=current_user.id).all()
    data = {}
    for t in transactions:
        key = t.date.strftime('%Y-%m')
        if key not in data:
            data[key] = {'Gelir': 0, 'Gider': 0}
        data[key][t.type] += t.amount

    months = sorted(data.keys())
    gelirler = [data[m]['Gelir'] for m in months]
    giderler = [data[m]['Gider'] for m in months]

    kategori_data = {}
    for t in transactions:
        if t.type == 'Gider':
            kategori_data[t.category] = kategori_data.get(t.category, 0) + t.amount

    return render_template('grafikler.html',
                           months=months,
                           gelirler=gelirler,
                           giderler=giderler,
                           kategori_data=kategori_data)

# === Grafik JSON API ===
@main.route('/grafik_json')
@login_required
def grafik_json():
    transactions = Transaction.query.filter_by(user_id=current_user.id).all()
    data = {}
    for t in transactions:
        key = t.date.strftime('%Y-%m')
        if key not in data:
            data[key] = {'Gelir': 0, 'Gider': 0}
        data[key][t.type] += t.amount
    return jsonify(data)

# === İşlem Ekle ===
@main.route('/ekle', methods=['GET', 'POST'])
@login_required
def ekle():
    wallets = Wallet.query.filter_by(user_id=current_user.id).all()
    if request.method == 'POST':
        amount = float(request.form['amount'])
        wallet_id = request.form.get('wallet_id')
        new_transaction = Transaction(
            user_id=current_user.id,
            wallet_id=int(wallet_id) if wallet_id else None,
            type=request.form['type'],
            category=request.form['category'],
            amount=amount,
            note=request.form.get('note', '')
        )
        db.session.add(new_transaction)

        # Cüzdan bakiyesi güncelle
        if wallet_id:
            w = Wallet.query.filter_by(id=int(wallet_id), user_id=current_user.id).first()
            if w:
                if request.form['type'] == 'Gelir':
                    w.balance = (w.balance or 0) + amount
                else:
                    w.balance = (w.balance or 0) - amount
        db.session.flush()
        _apply_goal_rules(new_transaction)
        db.session.commit()
        return redirect(url_for('main.index'))
    return render_template('ekle.html', wallets=wallets)


@main.route('/tekrarlayan', methods=['GET', 'POST'])
@login_required
def tekrarlayan():
    pref = _get_user_preference()
    wallets = Wallet.query.filter_by(user_id=current_user.id).all()
    if request.method == 'POST':
        next_run_str = request.form.get('next_run')
        next_run = datetime.strptime(next_run_str, '%Y-%m-%dT%H:%M') if next_run_str else datetime.utcnow()
        end_date_str = request.form.get('end_date')
        end_date = datetime.strptime(end_date_str, '%Y-%m-%dT%H:%M') if end_date_str else None
        recurring = RecurringTransaction(
            user_id=current_user.id,
            wallet_id=int(request.form['wallet_id']) if request.form.get('wallet_id') else None,
            type=request.form['type'],
            category=request.form['category'],
            amount=float(request.form['amount']),
            frequency=request.form['frequency'],
            next_run=next_run,
            end_date=end_date,
            note=request.form.get('note', '')
        )
        db.session.add(recurring)
        db.session.commit()
        flash('Tekrarlayan işlem kaydedildi.', 'success')
        return redirect(url_for('main.tekrarlayan'))

    items = (RecurringTransaction.query
             .filter_by(user_id=current_user.id)
             .order_by(RecurringTransaction.next_run.asc())
             .all())
    return render_template('tekrarlayan.html', wallets=wallets, items=items, base_currency=pref.base_currency)


@main.route('/tekrarlayan/<int:item_id>/update', methods=['POST'])
@login_required
def tekrarlayan_update(item_id: int):
    item = (RecurringTransaction.query
            .filter_by(id=item_id, user_id=current_user.id)
            .first_or_404())
    next_run_str = request.form.get('next_run')
    end_date_str = request.form.get('end_date')
    item.type = request.form['type']
    item.category = request.form['category']
    item.amount = float(request.form['amount'])
    item.frequency = request.form['frequency']
    item.wallet_id = int(request.form['wallet_id']) if request.form.get('wallet_id') else None
    item.note = request.form.get('note', '')
    item.next_run = datetime.strptime(next_run_str, '%Y-%m-%dT%H:%M') if next_run_str else item.next_run
    item.end_date = datetime.strptime(end_date_str, '%Y-%m-%dT%H:%M') if end_date_str else None
    db.session.commit()
    flash('Tekrarlayan işlem güncellendi.', 'success')
    return redirect(url_for('main.tekrarlayan'))


@main.route('/tekrarlayan/<int:item_id>/toggle', methods=['POST'])
@login_required
def tekrarlayan_toggle(item_id: int):
    item = (RecurringTransaction.query
            .filter_by(id=item_id, user_id=current_user.id)
            .first_or_404())
    item.is_active = not item.is_active
    db.session.commit()
    flash('Tekrarlayan işlem durumu güncellendi.', 'info')
    return redirect(url_for('main.tekrarlayan'))


@main.route('/tekrarlayan/<int:item_id>/delete', methods=['POST'])
@login_required
def tekrarlayan_delete(item_id: int):
    item = (RecurringTransaction.query
            .filter_by(id=item_id, user_id=current_user.id)
            .first_or_404())
    db.session.delete(item)
    db.session.commit()
    flash('Tekrarlayan işlem silindi.', 'warning')
    return redirect(url_for('main.tekrarlayan'))


@main.route('/transaction/<int:transaction_id>/update', methods=['POST'])
@login_required
def transaction_update(transaction_id: int):
    transaction = (Transaction.query
                   .filter_by(id=transaction_id, user_id=current_user.id)
                   .first_or_404())

    old_wallet = transaction.wallet
    _adjust_wallet_balance(old_wallet, transaction.type, transaction.amount, direction=-1)

    new_type = request.form['type']
    new_category = request.form['category']
    new_amount = float(request.form['amount'])
    new_date_str = request.form.get('date')
    new_note = request.form.get('note', '')
    new_wallet_id = request.form.get('wallet_id')

    transaction.type = new_type
    transaction.category = new_category
    transaction.amount = new_amount
    transaction.note = new_note

    if new_date_str:
        transaction.date = datetime.strptime(new_date_str, '%Y-%m-%dT%H:%M')

    if new_wallet_id:
        transaction.wallet = (Wallet.query
                              .filter_by(id=int(new_wallet_id), user_id=current_user.id)
                              .first_or_404())
    else:
        transaction.wallet = None

    _adjust_wallet_balance(transaction.wallet, transaction.type, transaction.amount, direction=1)
    db.session.commit()
    flash('Kayıt güncellendi.', 'success')
    return redirect(url_for('main.index'))


@main.route('/transaction/<int:transaction_id>/delete', methods=['POST'])
@login_required
def transaction_delete(transaction_id: int):
    transaction = (Transaction.query
                   .filter_by(id=transaction_id, user_id=current_user.id)
                   .first_or_404())

    _adjust_wallet_balance(transaction.wallet, transaction.type, transaction.amount, direction=-1)
    db.session.delete(transaction)
    db.session.commit()
    flash('Kayıt silindi.', 'info')
    return redirect(url_for('main.index'))

# === Hedef İşlemleri ===
@main.route('/hedef', methods=['GET', 'POST'])
@login_required
def hedef():
    if request.method == 'POST':
        new_goal = Goal(
            user_id=current_user.id,
            name=request.form['name'],
            target_amount=float(request.form['target'])
        )
        db.session.add(new_goal)
        db.session.commit()
        return redirect(url_for('main.index'))
    rules = GoalRule.query.filter_by(user_id=current_user.id).all()
    wallets = Wallet.query.filter_by(user_id=current_user.id).all()
    goals = Goal.query.filter_by(user_id=current_user.id).all()
    return render_template('hedef.html', rules=rules, wallets=wallets, goals=goals)


@main.route('/hedef/kural', methods=['POST'])
@login_required
def hedef_kural_ekle():
    goal_id = int(request.form['goal_id'])
    percentage = float(request.form['percentage'])
    wallet_id = request.form.get('wallet_id')
    rule = GoalRule(
        user_id=current_user.id,
        goal_id=goal_id,
        percentage=percentage,
        source_type=request.form.get('source_type', 'Gelir'),
        wallet_id=int(wallet_id) if wallet_id else None,
        note=request.form.get('note', '')
    )
    db.session.add(rule)
    db.session.commit()
    flash('Otomatik hedef kuralı eklendi.', 'success')
    return redirect(url_for('main.hedef'))


@main.route('/hedef/kural/<int:rule_id>/toggle', methods=['POST'])
@login_required
def hedef_kural_toggle(rule_id: int):
    rule = (GoalRule.query
            .filter_by(id=rule_id, user_id=current_user.id)
            .first_or_404())
    rule.is_active = not rule.is_active
    db.session.commit()
    flash('Kural durumu güncellendi.', 'info')
    return redirect(url_for('main.hedef'))


@main.route('/hedef/kural/<int:rule_id>/delete', methods=['POST'])
@login_required
def hedef_kural_sil(rule_id: int):
    rule = (GoalRule.query
            .filter_by(id=rule_id, user_id=current_user.id)
            .first_or_404())
    db.session.delete(rule)
    db.session.commit()
    flash('Kural kaldırıldı.', 'warning')
    return redirect(url_for('main.hedef'))

@main.route('/hedef/duzenle/<int:goal_id>', methods=['GET', 'POST'])
@login_required
def hedef_duzenle(goal_id):
    g = Goal.query.filter_by(id=goal_id, user_id=current_user.id).first_or_404()
    if request.method == 'POST':
        g.name = request.form['name']
        g.target_amount = float(request.form['target'])
        g.current_amount = float(request.form['current'])
        db.session.commit()
        return redirect(url_for('main.index'))
    return render_template('hedef_duzenle.html', goal=g)

@main.route('/hedef/sil/<int:goal_id>', methods=['POST'])
@login_required
def hedef_sil(goal_id):
    g = Goal.query.filter_by(id=goal_id, user_id=current_user.id).first_or_404()
    archive = GoalArchive(
        original_id=g.id,
        name=g.name,
        target_amount=g.target_amount,
        current_amount=g.current_amount
    )
    db.session.add(archive)
    db.session.delete(g)
    db.session.commit()
    return redirect(url_for('main.index'))

@main.route('/arsiv')
@login_required
def arsiv():
    records = GoalArchive.query.order_by(GoalArchive.deleted_at.desc()).all()
    return render_template('arsiv.html', records=records)

@main.route('/arsiv/geri_al/<int:archive_id>', methods=['POST'])
@login_required
def arsiv_geri_al(archive_id):
    record = GoalArchive.query.get_or_404(archive_id)
    restored = Goal(
        user_id=current_user.id,
        name=record.name,
        target_amount=record.target_amount,
        current_amount=record.current_amount
    )
    db.session.add(restored)
    db.session.delete(record)
    db.session.commit()
    return redirect(url_for('main.arsiv'))

@main.route('/hedef/aktar/<int:goal_id>', methods=['POST'])
@login_required
def hedef_aktar(goal_id):
    g = Goal.query.filter_by(id=goal_id, user_id=current_user.id).first_or_404()
    try:
        amount = float(request.form['amount'])
    except (KeyError, TypeError, ValueError):
        flash('Geçerli bir tutar girin.', 'danger')
        return redirect(url_for('main.index'))

    if amount <= 0:
        flash('Aktarım tutarı sıfırdan büyük olmalı.', 'warning')
        return redirect(url_for('main.index'))

    wallet_id_raw = request.form.get('wallet_id')
    if not wallet_id_raw:
        flash('Aktarım için bir cüzdan seçmelisiniz.', 'warning')
        return redirect(url_for('main.index'))

    try:
        wallet_id = int(wallet_id_raw)
    except (TypeError, ValueError):
        flash('Seçilen cüzdan geçersiz.', 'danger')
        return redirect(url_for('main.index'))

    wallet = (Wallet.query
              .filter_by(id=wallet_id, user_id=current_user.id)
              .first())
    if not wallet:
        flash('Seçilen cüzdan bulunamadı.', 'danger')
        return redirect(url_for('main.index'))

    if (wallet.balance or 0) < amount:
        flash('Seçilen cüzdanda yeterli bakiye yok.', 'danger')
        return redirect(url_for('main.index'))
    date_str = request.form.get('date')
    note = request.form.get('note', '')
    dt = datetime.strptime(date_str, '%Y-%m-%d') if date_str else datetime.utcnow()

    g.current_amount = (g.current_amount or 0) + amount
    wallet.balance = (wallet.balance or 0) - amount
    tr = GoalTransfer(goal_id=goal_id, amount=amount, date=dt, note=note, wallet_id=wallet.id)
    db.session.add(tr)

    db.session.commit()
    flash('Birikim hedefi güncellendi.', 'success')
    return redirect(url_for('main.index'))

@main.route('/hedef/gecmis/<int:goal_id>')
@login_required
def hedef_gecmis(goal_id):
    g = Goal.query.filter_by(id=goal_id, user_id=current_user.id).first_or_404()
    transfers = (GoalTransfer.query
                 .filter_by(goal_id=goal_id)
                 .order_by(GoalTransfer.date.desc())
                 .all())
    return render_template('hedef_gecmis.html', goal=g, transfers=transfers)

# === Filtreleme ve Arama ===
@main.route('/filtre', methods=['GET', 'POST'])
@login_required
def filtre():
    results = []
    if request.method == 'POST':
        kategori = request.form.get('kategori')
        baslangic = request.form.get('baslangic')
        bitis = request.form.get('bitis')
        min_tutar = request.form.get('min_tutar')
        max_tutar = request.form.get('max_tutar')
        not_icerik = request.form.get('not_icerik')

        sorgu = Transaction.query.filter_by(user_id=current_user.id)

        if kategori:
            sorgu = sorgu.filter(Transaction.category.ilike(f"%{kategori}%"))
        if baslangic:
            sorgu = sorgu.filter(Transaction.date >= datetime.strptime(baslangic, '%Y-%m-%d'))
        if bitis:
            sorgu = sorgu.filter(Transaction.date <= datetime.strptime(bitis, '%Y-%m-%d'))
        if min_tutar:
            sorgu = sorgu.filter(Transaction.amount >= float(min_tutar))
        if max_tutar:
            sorgu = sorgu.filter(Transaction.amount <= float(max_tutar))
        if not_icerik:
            sorgu = sorgu.filter(Transaction.note.ilike(f"%{not_icerik}%"))

        results = sorgu.order_by(Transaction.date.desc()).all()
    return render_template('filtre.html', results=results)


# === Bütçe Limitleri ===
@main.route('/butceler', methods=['GET', 'POST'])
@login_required
def butceler():
    pref = _get_user_preference()
    if request.method == 'POST':
        budget = CategoryBudget(
            user_id=current_user.id,
            category=request.form['category'],
            period=request.form.get('period', 'aylik'),
            limit_amount=float(request.form['limit_amount']),
            currency=request.form.get('currency', pref.base_currency),
            warning_threshold=float(request.form.get('warning_threshold', 0.8))
        )
        db.session.add(budget)
        db.session.commit()
        flash('Bütçe limiti eklendi.', 'success')
        return redirect(url_for('main.butceler'))

    budgets = (CategoryBudget.query
               .filter_by(user_id=current_user.id)
               .order_by(CategoryBudget.category.asc())
               .all())
    return render_template('butceler.html', budgets=budgets, base_currency=pref.base_currency)


@main.route('/butceler/<int:budget_id>/update', methods=['POST'])
@login_required
def butce_guncelle(budget_id: int):
    budget = (CategoryBudget.query
              .filter_by(id=budget_id, user_id=current_user.id)
              .first_or_404())
    budget.category = request.form['category']
    budget.period = request.form.get('period', budget.period)
    limit_value = request.form.get('limit_amount')
    if limit_value:
        budget.limit_amount = float(limit_value)
    currency_value = request.form.get('currency')
    if currency_value:
        budget.currency = currency_value
    threshold_value = request.form.get('warning_threshold')
    if threshold_value:
        budget.warning_threshold = float(threshold_value)
    budget.is_active = bool(request.form.get('is_active'))
    db.session.commit()
    flash('Bütçe güncellendi.', 'success')
    return redirect(url_for('main.butceler'))


@main.route('/butceler/<int:budget_id>/delete', methods=['POST'])
@login_required
def butce_sil(budget_id: int):
    budget = (CategoryBudget.query
              .filter_by(id=budget_id, user_id=current_user.id)
              .first_or_404())
    db.session.delete(budget)
    db.session.commit()
    flash('Bütçe kaldırıldı.', 'warning')
    return redirect(url_for('main.butceler'))


# === Cüzdanlar (Hesaplar) ===
@main.route('/cuzdanlar', methods=['GET', 'POST'])
@login_required
def cuzdanlar():
    if request.method == 'POST':
        name = request.form['name']
        currency = request.form.get('currency', 'TRY')
        new_wallet = Wallet(user_id=current_user.id, name=name, balance=0.0)
        db.session.add(new_wallet)
        db.session.commit()
        return redirect(url_for('main.cuzdanlar'))

    wallets = Wallet.query.filter_by(user_id=current_user.id).all()
    return render_template('cuzdanlar.html', wallets=wallets)


@main.route('/cuzdan/<int:wallet_id>/update', methods=['POST'])
@login_required
def cuzdan_guncelle(wallet_id: int):
    wallet = Wallet.query.filter_by(id=wallet_id, user_id=current_user.id).first_or_404()
    wallet.name = request.form['name']
    wallet.currency = request.form.get('currency', wallet.currency)
    balance_value = request.form.get('balance')
    if balance_value is not None and balance_value != '':
        wallet.balance = float(balance_value)
    db.session.commit()
    flash('Cüzdan güncellendi.', 'success')
    return redirect(url_for('main.cuzdanlar'))


@main.route('/cuzdan/<int:wallet_id>/delete', methods=['POST'])
@login_required
def cuzdan_sil(wallet_id: int):
    wallet = Wallet.query.filter_by(id=wallet_id, user_id=current_user.id).first_or_404()

    positions = InvestmentPosition.query.filter_by(user_id=current_user.id, wallet_id=wallet.id).all()
    for position in positions:
        position.wallet_id = None

    db.session.delete(wallet)
    db.session.commit()
    flash('Cüzdan silindi.', 'info')
    return redirect(url_for('main.cuzdanlar'))

# === Hesaplar Arası Transfer ===
@main.route('/transfer', methods=['GET', 'POST'])
@login_required
def transfer():
    wallets = Wallet.query.filter_by(user_id=current_user.id).all()
    if request.method == 'POST':
        src_id = int(request.form['src_wallet'])
        dst_id = int(request.form['dst_wallet'])
        amount = float(request.form['amount'])
        note = request.form.get('note', '')

        if src_id == dst_id:
            return redirect(url_for('main.transfer'))

        src = Wallet.query.filter_by(id=src_id, user_id=current_user.id).first_or_404()
        dst = Wallet.query.filter_by(id=dst_id, user_id=current_user.id).first_or_404()

        src.balance -= amount
        dst.balance += amount

        db.session.add(Transaction(
            user_id=current_user.id, wallet_id=src.id,
            type='Gider', category='Transfer-Çıkış',
            amount=amount, note=f'Transfer: {note}'
        ))

        db.session.add(Transaction(
            user_id=current_user.id, wallet_id=dst.id,
            type='Gelir', category='Transfer-Giriş',
            amount=amount, note=f'Transfer: {note}'
        ))

        db.session.commit()
        return redirect(url_for('main.cuzdanlar'))
    return render_template('transfer.html', wallets=wallets)


# === Ayarlar ve Döviz Kurları ===
@main.route('/ayarlar', methods=['GET', 'POST'])
@login_required
def ayarlar():
    pref = _get_user_preference()
    if request.method == 'POST':
        pref.base_currency = request.form.get('base_currency', pref.base_currency).upper()
        pref.timezone = request.form.get('timezone', pref.timezone)
        db.session.commit()
        flash('Kullanıcı ayarları güncellendi.', 'success')
        return redirect(url_for('main.ayarlar'))

    rates = ExchangeRate.query.order_by(ExchangeRate.base_currency.asc(), ExchangeRate.quote_currency.asc()).all()
    return render_template('ayarlar.html', pref=pref, rates=rates)


@main.route('/kur', methods=['POST'])
@login_required
def kur_ekle():
    base = request.form['base_currency'].upper()
    quote = request.form['quote_currency'].upper()
    rate_value = float(request.form['rate'])
    rate = ExchangeRate.query.filter_by(base_currency=base, quote_currency=quote).first()
    if rate:
        rate.rate = rate_value
        rate.fetched_at = datetime.utcnow()
    else:
        rate = ExchangeRate(base_currency=base, quote_currency=quote, rate=rate_value)
        db.session.add(rate)
    db.session.commit()
    flash('Döviz kuru kaydedildi.', 'success')
    return redirect(url_for('main.ayarlar'))


@main.route('/kur/<int:rate_id>/delete', methods=['POST'])
@login_required
def kur_sil(rate_id: int):
    rate = ExchangeRate.query.filter_by(id=rate_id).first_or_404()
    db.session.delete(rate)
    db.session.commit()
    flash('Kur kaydı silindi.', 'warning')
    return redirect(url_for('main.ayarlar'))


# === Rapor ve CSV Dışa Aktarma ===
@main.route('/rapor')
@login_required
def rapor():
    pref = _get_user_preference()
    transactions = Transaction.query.filter_by(user_id=current_user.id).order_by(Transaction.date.asc()).all()
    monthly_summary: Dict[str, Dict[str, float]] = defaultdict(lambda: {'Gelir': 0.0, 'Gider': 0.0})
    rates = _get_rate_map()
    for t in transactions:
        month_key = t.date.strftime('%Y-%m')
        currency = t.wallet.currency if t.wallet else pref.base_currency
        amount_base = _convert_currency(t.amount, currency, pref.base_currency, rates)
        monthly_summary[month_key][t.type] += amount_base

    recent_snapshots = (PortfolioSnapshot.query
                        .filter_by(user_id=current_user.id)
                        .order_by(PortfolioSnapshot.created_at.desc())
                        .limit(30)
                        .all())

    budgets = CategoryBudget.query.filter_by(user_id=current_user.id, is_active=True).all()
    budget_usage = _calculate_budget_usage(transactions, budgets, pref.base_currency)

    recurring = (RecurringTransaction.query
                 .filter_by(user_id=current_user.id, is_active=True)
                 .order_by(RecurringTransaction.next_run.asc())
                 .all())

    return render_template('rapor.html',
                           monthly_summary=monthly_summary,
                           snapshots=list(reversed(recent_snapshots)),
                           budget_usage=budget_usage,
                           base_currency=pref.base_currency,
                           recurring=recurring)

def _csv_response(filename, header, rows):
    si = StringIO()
    cw = csv.writer(si)
    cw.writerow(header)
    cw.writerows(rows)
    output = si.getvalue().encode('utf-8-sig')
    return Response(output, mimetype='text/csv; charset=utf-8',
                    headers={'Content-Disposition': f'attachment; filename="{filename}"'})

@main.route('/export/transactions.csv')
@login_required
def export_transactions_csv():
    q = Transaction.query.filter_by(user_id=current_user.id).order_by(Transaction.date.desc())
    header = ['ID', 'Tür', 'Kategori', 'Tutar', 'Tarih', 'Not']
    rows = [[t.id, t.type, t.category, t.amount, t.date.strftime('%Y-%m-%d'), t.note or ''] for t in q.all()]
    return _csv_response('islemler.csv', header, rows)

@main.route('/export/wallets.csv')
@login_required
def export_wallets_csv():
    q = Wallet.query.filter_by(user_id=current_user.id)
    header = ['ID', 'Ad', 'Bakiye']
    rows = [[w.id, w.name, w.balance] for w in q.all()]
    return _csv_response('cuzdanlar.csv', header, rows)

@main.route('/export/goals.csv')
@login_required
def export_goals_csv():
    q = Goal.query.filter_by(user_id=current_user.id)
    header = ['ID', 'Hedef Adı', 'Hedef Tutarı', 'Mevcut Tutar']
    rows = [[g.id, g.name, g.target_amount, g.current_amount] for g in q.all()]
    return _csv_response('hedefler.csv', header, rows)

@main.route('/export/goal_transfers.csv')
@login_required
def export_goal_transfers_csv():
    goal_ids = [g.id for g in Goal.query.filter_by(user_id=current_user.id).all()]
    q = GoalTransfer.query.filter(GoalTransfer.goal_id.in_(goal_ids)).order_by(GoalTransfer.date.desc())
    header = ['ID', 'Hedef ID', 'Cüzdan ID', 'Cüzdan', 'Tutar', 'Tarih', 'Not']
    rows = [
        [
            t.id,
            t.goal_id,
            t.wallet_id or '',
            t.wallet.name if t.wallet else '',
            t.amount,
            t.date.strftime('%Y-%m-%d'),
            t.note or ''
        ]
        for t in q.all()
    ]
    return _csv_response('hedef_aktarimlari.csv', header, rows)


@main.route('/export/budgets.csv')
@login_required
def export_budgets_csv():
    budgets = CategoryBudget.query.filter_by(user_id=current_user.id).all()
    header = ['ID', 'Kategori', 'Periyot', 'Limit', 'Para Birimi', 'Uyarı Eşiği']
    rows = [[b.id, b.category, b.period, b.limit_amount, b.currency, b.warning_threshold] for b in budgets]
    return _csv_response('butceler.csv', header, rows)


@main.route('/export/portfolio.csv')
@login_required
def export_portfolio_csv():
    positions = InvestmentPosition.query.filter_by(user_id=current_user.id).all()
    header = ['Pozisyon ID', 'Varlık', 'Miktar', 'Ort. Maliyet', 'Cüzdan']
    rows = []
    for pos in positions:
        rows.append([
            pos.id,
            pos.asset.symbol if pos.asset else '',
            pos.quantity,
            pos.average_price,
            pos.wallet.name if pos.wallet else '',
        ])
    return _csv_response('portfoy.csv', header, rows)


@main.route('/ongoruler')
@login_required
def ongoruler():
    pref = _get_user_preference()
    base_currency = pref.base_currency
    transactions = (Transaction.query
                    .filter_by(user_id=current_user.id)
                    .order_by(Transaction.date.desc())
                    .all())
    forecast = _generate_cashflow_forecast(transactions, base_currency)
    net_daily = max(forecast['daily_income'] - forecast['daily_expense'], 0)
    goals = Goal.query.filter_by(user_id=current_user.id).all()
    goal_projection = _project_goal_progress(goals, net_daily)
    budgets = CategoryBudget.query.filter_by(user_id=current_user.id, is_active=True).all()
    budget_usage = _calculate_budget_usage(transactions, budgets, base_currency)
    investment_metrics = _build_portfolio_metrics(base_currency, store_snapshot=False)
    recurring = (RecurringTransaction.query
                 .filter_by(user_id=current_user.id, is_active=True)
                 .order_by(RecurringTransaction.next_run.asc())
                 .all())
    return render_template(
        'insights.html',
        forecast=forecast,
        goal_projection=goal_projection,
        budget_usage=budget_usage,
        investment_metrics=investment_metrics,
        recurring=recurring,
        base_currency=base_currency,
    )


@main.route('/entegrasyonlar', methods=['GET', 'POST'])
@login_required
def entegrasyonlar():
    accounts = (LinkedAccount.query
                .filter_by(user_id=current_user.id)
                .order_by(LinkedAccount.created_at.desc())
                .all())
    imported = 0
    errors: List[str] = []
    if request.method == 'POST':
        form_type = request.form.get('form_type')
        try:
            if form_type == 'account':
                provider = request.form['provider'].strip()
                account_name = request.form['account_name'].strip()
                account_number = request.form.get('account_number', '').strip() or None
                currency = request.form.get('currency', 'TRY').strip().upper()
                account = LinkedAccount(
                    user_id=current_user.id,
                    provider=provider,
                    account_name=account_name,
                    account_number=account_number,
                    currency=currency,
                )
                db.session.add(account)
                db.session.commit()
                flash('Bağlı hesap oluşturuldu.', 'success')
                return redirect(url_for('main.entegrasyonlar'))
            elif form_type == 'delete_account':
                account_id = int(request.form['account_id'])
                account = LinkedAccount.query.filter_by(id=account_id, user_id=current_user.id).first_or_404()
                LinkedTransaction.query.filter_by(account_id=account.id).delete()
                db.session.delete(account)
                db.session.commit()
                flash('Bağlı hesap ve ilişkili hareketler silindi.', 'warning')
                return redirect(url_for('main.entegrasyonlar'))
            elif form_type == 'import':
                account_id = int(request.form['account_id'])
                wallet_id = request.form.get('wallet_id')
                create_transactions = request.form.get('create_transactions') == 'on'
                upload = request.files.get('csv_file')
                if not upload or upload.filename == '':
                    raise ValueError('Lütfen içe aktarılacak bir CSV dosyası seçin.')
                account = LinkedAccount.query.filter_by(id=account_id, user_id=current_user.id).first_or_404()
                content = upload.read().decode('utf-8-sig')
                reader = csv.DictReader(StringIO(content))
                wallet = None
                if wallet_id:
                    wallet = Wallet.query.filter_by(id=int(wallet_id), user_id=current_user.id).first()
                for row in reader:
                    try:
                        amount = float(row.get('amount') or row.get('tutar') or 0)
                        raw_type = (row.get('type') or row.get('tur') or 'Gider').strip().lower()
                        tx_type = 'Gelir' if raw_type in ('gelir', 'income', 'deposit') else 'Gider'
                        category = row.get('category') or row.get('kategori') or 'Genel'
                        description = row.get('description') or row.get('aciklama') or ''
                        date_str = row.get('date') or row.get('tarih')
                        occurred_at = datetime.strptime(date_str, '%Y-%m-%d') if date_str else datetime.utcnow()
                        external_id = row.get('id') or row.get('external_id')

                        linked = LinkedTransaction(
                            account_id=account.id,
                            external_id=external_id,
                            type=tx_type,
                            category=category,
                            amount=amount,
                            currency=account.currency,
                            occurred_at=occurred_at,
                            description=description,
                        )
                        db.session.add(linked)

                        if create_transactions:
                            trx = Transaction(
                                user_id=current_user.id,
                                wallet_id=wallet.id if wallet else None,
                                type=tx_type,
                                category=category,
                                amount=amount,
                                date=occurred_at,
                                note=f"{description} (İçe aktarım)"
                            )
                            db.session.add(trx)
                            db.session.flush()
                            _adjust_wallet_balance(wallet, tx_type, amount, direction=1)
                            if tx_type == 'Gelir':
                                _apply_goal_rules(trx)
                        imported += 1
                    except Exception as import_err:
                        errors.append(str(import_err))
                account.last_sync_at = datetime.utcnow()
                db.session.commit()
                if imported:
                    flash(f'{imported} hareket içe aktarıldı.', 'success')
                    _create_notification(
                        'İçe Aktarım Tamamlandı',
                        f'{account.account_name} hesabından {imported} hareket başarıyla içe aktarıldı.',
                        dedupe_key=f'import-{account.id}'
                    )
                if errors:
                    flash('Bazı satırlar içe aktarılamadı: ' + '; '.join(errors[:3]), 'warning')
                return redirect(url_for('main.entegrasyonlar'))
        except Exception as exc:
            db.session.rollback()
            flash(str(exc), 'danger')
    wallets = Wallet.query.filter_by(user_id=current_user.id).all()
    return render_template('integrations.html', accounts=accounts, wallets=wallets)


@main.route('/bildirimler', methods=['GET', 'POST'])
@login_required
def bildirimler():
    pref = _get_notification_pref()
    notifications = (Notification.query
                     .filter_by(user_id=current_user.id)
                     .order_by(Notification.created_at.desc())
                     .all())
    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'read_all':
            Notification.query.filter_by(user_id=current_user.id, is_read=False).update({'is_read': True})
            db.session.commit()
            flash('Tüm bildirimler okundu olarak işaretlendi.', 'success')
            return redirect(url_for('main.bildirimler'))
        if action == 'preferences':
            pref.email_enabled = 'email_enabled' in request.form
            pref.sms_enabled = 'sms_enabled' in request.form
            pref.push_enabled = 'push_enabled' in request.form
            threshold_value = request.form.get('budget_threshold')
            if threshold_value:
                try:
                    percent = float(threshold_value)
                    pref.budget_threshold = max(0.1, min(percent / 100.0, 1.0))
                except ValueError:
                    pass
            pref.goal_reminders_enabled = 'goal_reminders_enabled' in request.form
            db.session.commit()
            flash('Bildirim tercihleri güncellendi.', 'success')
            return redirect(url_for('main.bildirimler'))
    return render_template('notifications.html', notifications=notifications, pref=pref)


@main.route('/bildirimler/<int:notification_id>/okundu', methods=['POST'])
@login_required
def bildirim_okundu(notification_id: int):
    notification = Notification.query.filter_by(id=notification_id, user_id=current_user.id).first_or_404()
    notification.is_read = True
    db.session.commit()
    return redirect(url_for('main.bildirimler'))


@main.route('/guvenlik', methods=['GET', 'POST'])
@login_required
def guvenlik():
    setting = _ensure_security_setting()
    secret_display = None
    backup_codes: List[str] = []
    if request.method == 'POST':
        form_type = request.form.get('form_type')
        if form_type == 'prepare_totp':
            if not setting.totp_secret:
                setting.totp_secret = base64.b32encode(secrets.token_bytes(20)).decode('utf-8').rstrip('=')
            secret_display = setting.totp_secret
            db.session.commit()
        elif form_type == 'verify_totp':
            code = request.form.get('verification_code', '')
            if _verify_totp(setting.totp_secret, code):
                setting.is_totp_enabled = True
                if not setting.backup_codes:
                    backup_codes = _generate_backup_codes()
                    setting.backup_codes = '\n'.join(backup_codes)
                db.session.commit()
                flash('İki aşamalı doğrulama etkinleştirildi.', 'success')
                return redirect(url_for('main.guvenlik'))
            else:
                flash('Doğrulama kodu geçersiz.', 'danger')
                secret_display = setting.totp_secret
        elif form_type == 'disable_totp':
            setting.is_totp_enabled = False
            setting.totp_secret = None
            setting.backup_codes = None
            db.session.commit()
            flash('İki aşamalı doğrulama kapatıldı.', 'info')
            return redirect(url_for('main.guvenlik'))
        elif form_type == 'regenerate_backup':
            backup_codes = _generate_backup_codes()
            setting.backup_codes = '\n'.join(backup_codes)
            db.session.commit()
            flash('Yedek kodlar yenilendi.', 'success')
    if not backup_codes and setting.backup_codes:
        backup_codes = setting.backup_codes.splitlines()
    otpauth_url = None
    if setting.totp_secret:
        issuer = 'ButceApp'
        otpauth_url = (
            f"otpauth://totp/{issuer}:{current_user.username}?secret={setting.totp_secret}&issuer={issuer}&algorithm=SHA1&digits=6&period=30"
        )
    return render_template(
        'security.html',
        setting=setting,
        secret_display=secret_display,
        backup_codes=backup_codes,
        otpauth_url=otpauth_url,
    )


@main.route('/paylasim', methods=['GET', 'POST'])
@login_required
def paylasim():
    pref = _get_user_preference()
    base_currency = pref.base_currency
    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'invite':
            username = request.form['username'].strip()
            role = request.form.get('role', 'goruntule')
            user = User.query.filter_by(username=username).first()
            if not user:
                flash('Kullanıcı bulunamadı.', 'danger')
            elif user.id == current_user.id:
                flash('Kendinize paylaşım yapamazsınız.', 'warning')
            else:
                shared = SharedAccess.query.filter_by(owner_id=current_user.id, member_id=user.id).first()
                if not shared:
                    shared = SharedAccess(owner_id=current_user.id, member_id=user.id, role=role)
                    db.session.add(shared)
                    db.session.commit()
                    flash(f"{username} kullanıcısına erişim izni verildi.", 'success')
                else:
                    shared.role = role
                    db.session.commit()
                    flash('Paylaşım rolü güncellendi.', 'info')
            return redirect(url_for('main.paylasim'))
        elif action == 'remove':
            share_id = int(request.form['share_id'])
            share = SharedAccess.query.filter_by(id=share_id, owner_id=current_user.id).first_or_404()
            db.session.delete(share)
            db.session.commit()
            flash('Paylaşım kaldırıldı.', 'info')
            return redirect(url_for('main.paylasim'))
    shares_out = SharedAccess.query.filter_by(owner_id=current_user.id).all()
    shares_in = SharedAccess.query.filter_by(member_id=current_user.id).all()
    selected_owner_id = request.args.get('owner_id', type=int)
    owner_summary = None
    if selected_owner_id:
        if selected_owner_id in _accessible_user_ids(include_self=True):
            owner_summary = _shared_summary(selected_owner_id, base_currency)
        else:
            flash('Bu kullanıcının verilerine erişim yetkiniz yok.', 'danger')
    return render_template(
        'collaboration.html',
        shares_out=shares_out,
        shares_in=shares_in,
        owner_summary=owner_summary,
        base_currency=base_currency,
    )


@main.route('/gelistirici', methods=['GET', 'POST'])
@login_required
def gelistirici():
    tokens = (ApiToken.query
              .filter_by(user_id=current_user.id)
              .order_by(ApiToken.created_at.desc())
              .all())
    new_token_value = None
    if request.method == 'POST':
        form_type = request.form.get('form_type')
        if form_type == 'create':
            name = request.form['name'].strip() or f'Anahtar-{datetime.utcnow().strftime("%Y%m%d%H%M")}'
            raw_token = secrets.token_hex(16)
            token = ApiToken(
                user_id=current_user.id,
                name=name,
                token_hash=generate_password_hash(raw_token),
            )
            db.session.add(token)
            db.session.commit()
            new_token_value = raw_token
            flash('Yeni API anahtarı oluşturuldu. Anahtarı güvenli bir yerde saklayın.', 'success')
        elif form_type == 'revoke':
            token_id = int(request.form['token_id'])
            token = ApiToken.query.filter_by(id=token_id, user_id=current_user.id).first_or_404()
            token.is_active = False
            db.session.commit()
            flash('API anahtarı pasifleştirildi.', 'info')
            return redirect(url_for('main.gelistirici'))
    return render_template('developer.html', tokens=tokens, new_token_value=new_token_value)


@main.route('/api/v1/summary')
def api_summary():
    api_key = request.headers.get('X-API-KEY') or request.args.get('api_key')
    if not api_key:
        return make_response(jsonify({'error': 'API anahtarı gerekli'}), 401)
    token_entry = None
    for token in ApiToken.query.filter_by(is_active=True).all():
        if token.verify_token(api_key):
            token_entry = token
            break
    if not token_entry:
        return make_response(jsonify({'error': 'API anahtarı geçersiz'}), 403)

    token_entry.last_used_at = datetime.utcnow()
    db.session.commit()

    user_id = token_entry.user_id
    pref = UserPreference.query.filter_by(user_id=user_id).first()
    base_currency = pref.base_currency if pref else 'TRY'
    rates = _get_rate_map()

    transactions = Transaction.query.filter_by(user_id=user_id).all()
    total_income = 0.0
    total_expense = 0.0
    for tx in transactions:
        wallet_currency = tx.wallet.currency if tx.wallet else base_currency
        amount = _convert_currency(tx.amount, wallet_currency, base_currency, rates)
        if tx.type == 'Gelir':
            total_income += amount
        else:
            total_expense += amount

    wallets = Wallet.query.filter_by(user_id=user_id).all()
    goals = Goal.query.filter_by(user_id=user_id).all()
    positions = InvestmentPosition.query.filter_by(user_id=user_id).all()

    response = {
        'user_id': user_id,
        'base_currency': base_currency,
        'totals': {
            'income': total_income,
            'expense': total_expense,
            'balance': total_income - total_expense,
        },
        'wallets': [
            {
                'id': w.id,
                'name': w.name,
                'balance': w.balance,
                'currency': w.currency,
            }
            for w in wallets
        ],
        'goals': [
            {
                'id': g.id,
                'name': g.name,
                'target': g.target_amount,
                'current': g.current_amount,
            }
            for g in goals
        ],
        'investments': [
            {
                'position_id': p.id,
                'asset': p.asset.symbol if p.asset else None,
                'quantity': p.quantity,
                'average_price': p.average_price,
            }
            for p in positions
        ],
    }
    return jsonify(response)
