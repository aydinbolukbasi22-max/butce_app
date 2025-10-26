from flask import Blueprint, render_template, request, redirect, url_for, jsonify, Response, flash
from datetime import datetime
from flask_login import login_required, current_user
from io import StringIO
import csv
from app import db
from app.models import (
    Transaction,
    Wallet,
    Goal,
    GoalTransfer,
    GoalArchive,
    InvestmentAsset,
    InvestmentPosition,
    InvestmentTransaction,
    InvestmentPrice,
)

main = Blueprint('main', __name__)

@main.app_context_processor
def inject_now():
    return {'now': datetime.now}

# === Ana Sayfa ===
@main.route('/')
@login_required
def index():
    transactions = (Transaction.query
                    .filter_by(user_id=current_user.id)
                    .order_by(Transaction.date.desc())
                    .all())
    total_income = sum(t.amount for t in transactions if t.type == 'Gelir')
    total_expense = sum(t.amount for t in transactions if t.type == 'Gider')
    balance = total_income - total_expense
    goals = (Goal.query
             .filter_by(user_id=current_user.id)
             .order_by(Goal.id.desc())
             .all())
    wallets = Wallet.query.filter_by(user_id=current_user.id).all()

    investment_positions = InvestmentPosition.query.filter_by(user_id=current_user.id).all()
    total_investment_cost = sum(p.quantity * p.average_price for p in investment_positions)
    total_investment_value = 0.0
    for p in investment_positions:
        asset = p.asset
        latest_price = asset.latest_price_value() if asset else None
        total_investment_value += (latest_price or 0.0) * p.quantity
    total_investment_gain = total_investment_value - total_investment_cost

    return render_template('index.html',
                           transactions=transactions,
                           total_income=total_income,
                           total_expense=total_expense,
                           balance=balance,
                           goals=goals,
                           wallets=wallets,
                           total_investment_value=total_investment_value,
                           total_investment_cost=total_investment_cost,
                           total_investment_gain=total_investment_gain)


# === Yatırım Yönetimi ===
@main.route('/yatirimlar', methods=['GET', 'POST'])
@login_required
def yatirimlar():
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

    position_rows = []
    total_cost = 0.0
    total_value = 0.0
    for position in positions:
        asset = position.asset
        latest_price = asset.latest_price_value() if asset else None
        market_value = (latest_price or 0.0) * position.quantity
        cost = position.quantity * position.average_price
        total_cost += cost
        total_value += market_value
        position_rows.append({
            'position': position,
            'asset': asset,
            'latest_price': latest_price,
            'market_value': market_value,
            'cost': cost,
            'pnl': market_value - cost
        })

    total_gain = total_value - total_cost

    return render_template(
        'yatirimlar.html',
        assets=assets,
        wallets=wallets,
        positions=position_rows,
        total_value=total_value,
        total_cost=total_cost,
        total_gain=total_gain
    )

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

        db.session.commit()
        return redirect(url_for('main.index'))
    return render_template('ekle.html', wallets=wallets)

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
    return render_template('hedef.html')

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
    except (TypeError, ValueError):
        flash('Geçerli bir tutar giriniz.', 'warning')
        return redirect(url_for('main.index'))

    wallet_id_raw = request.form.get('wallet_id')
    if not wallet_id_raw:
        flash('Lütfen aktarım yapılacak cüzdanı seçin.', 'warning')
        return redirect(url_for('main.index'))

    wallet = Wallet.query.filter_by(id=int(wallet_id_raw), user_id=current_user.id).first()
    if not wallet:
        flash('Seçilen cüzdan bulunamadı.', 'danger')
        return redirect(url_for('main.index'))

    if amount <= 0:
        flash('Aktarım tutarı sıfırdan büyük olmalıdır.', 'warning')
        return redirect(url_for('main.index'))

    if wallet.balance < amount:
        flash('Cüzdan bakiyesi bu aktarım için yetersiz.', 'warning')
        return redirect(url_for('main.index'))

    date_str = request.form.get('date')
    note = request.form.get('note', '')
    dt = datetime.strptime(date_str, '%Y-%m-%d') if date_str else datetime.utcnow()

    g.current_amount = (g.current_amount or 0) + amount
    wallet.balance -= amount

    tr = GoalTransfer(goal_id=goal_id, amount=amount, date=dt, note=note, wallet_id=wallet.id)
    db.session.add(tr)

    db.session.commit()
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

# === Rapor ve CSV Dışa Aktarma ===
@main.route('/rapor')
@login_required
def rapor():
    return render_template('rapor.html')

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
    header = ['ID', 'Hedef ID', 'Tutar', 'Tarih', 'Not', 'Cüzdan']
    rows = [
        [
            t.id,
            t.goal_id,
            t.amount,
            t.date.strftime('%Y-%m-%d'),
            t.note or '',
            t.wallet.name if t.wallet else ''
        ]
        for t in q.all()
    ]
    return _csv_response('hedef_aktarimlari.csv', header, rows)
