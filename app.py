from flask import Flask, render_template, request, redirect, url_for, session, send_file, flash, abort
import qrcode
import io
from bakong_khqr import KHQR
import base64
from werkzeug.utils import secure_filename
import os
import sqlite3
from functools import wraps
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv('SECRET_KEY', 'fallback_secret_key')
app.config['UPLOAD_FOLDER'] = 'static/uploads'

# Database file
DATABASE = 'store.db'

# Ensure upload folder exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Bakong API credentials
BAKONG_TOKEN = os.getenv('BAKONG_TOKEN')
BAKONG_ACCOUNT = os.getenv('BAKONG_ACCOUNT')
MERCHANT_NAME = os.getenv('MERCHANT_NAME')
ADMIN_USERNAME = os.getenv('ADMIN_USERNAME')
ADMIN_PASSWORD = os.getenv('ADMIN_PASSWORD')

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('logged_in'):
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def init_db():
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS products
                 (id INTEGER PRIMARY KEY, name TEXT, price REAL, file_path TEXT, image_path TEXT)''')
    # Add sample data if empty
    c.execute("SELECT COUNT(*) FROM products")
    if c.fetchone()[0] == 0:
        c.execute("INSERT INTO products (name, price, file_path, image_path) VALUES (?, ?, ?, ?)",
                  ('Ebook: Learn Python', 5.00, 'files/ebook-python.pdf', 'static/uploads/ebook.jpg'))
        c.execute("INSERT INTO products (name, price, file_path, image_path) VALUES (?, ?, ?, ?)",
                  ('Music Pack', 3.00, 'files/music-pack.zip', 'static/uploads/music.jpg'))
    conn.commit()
    conn.close()

init_db()

def get_products():
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()
    c.execute("SELECT id, name, price, file_path, image_path FROM products")
    products = c.fetchall()
    conn.close()
    return [{'id': p[0], 'name': p[1], 'price': p[2], 'file_path': p[3], 'image_path': p[4]} for p in products]

def get_product(product_id):
    conn = sqlite3.connect(DATABASE)
    c = conn.cursor()
    c.execute("SELECT id, name, price, file_path, image_path FROM products WHERE id = ?", (product_id,))
    product = c.fetchone()
    conn.close()
    return {'id': product[0], 'name': product[1], 'price': product[2], 'file_path': product[3], 'image_path': product[4]} if product else None

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('logged_in'):
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Sample digital products
PRODUCTS = [
    {'id': 1, 'name': 'Ebook: Learn Python', 'price': 5.00, 'file': 'files/ebook-python.pdf'},
    {'id': 2, 'name': 'Music Pack', 'price': 3.00, 'file': 'files/music-pack.zip'},
]

@app.route('/')
def index():
    products = get_products()
    return render_template('index.html', products=products)

@app.route('/add_to_cart/<int:product_id>')
def add_to_cart(product_id):
    cart = session.get('cart', [])
    cart.append(product_id)
    session['cart'] = cart
    return redirect(url_for('index'))

@app.route('/cart')
def cart():
    cart = session.get('cart', [])
    items = [get_product(pid) for pid in cart if get_product(pid)]
    total = sum(p['price'] for p in items)
    return render_template('cart.html', items=items, total=total)

@app.route('/checkout')
def checkout():
    cart = session.get('cart', [])
    items = [get_product(pid) for pid in cart if get_product(pid)]
    total = sum(p['price'] for p in items)
    # Generate KHQR code using Bakong API
    khqr = KHQR(BAKONG_TOKEN)
    qr_string = khqr.create_qr(
        bank_account=BAKONG_ACCOUNT,
        merchant_name=MERCHANT_NAME,
        merchant_city='Phnom Penh',
        amount=total,
        currency='USD',
        store_label='Webstore',
        phone_number='85512345678',  # Replace with your phone
        bill_number=f'INV{len(cart)}',
        terminal_label='Online',
        static=False
    )
    md5_hash = khqr.generate_md5(qr_string)
    session['md5_hash'] = md5_hash  # Store for payment check
    img = qrcode.make(qr_string)
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    buf.seek(0)
    qr_image_b64 = base64.b64encode(buf.getvalue()).decode('utf-8')
    return render_template('checkout.html', items=items, total=total, khqr_data=qr_string, qr_image=qr_image_b64)

@app.route('/download/<int:product_id>')
def download(product_id):
    # In production, verify payment before allowing download
    md5_hash = session.get('md5_hash')
    if md5_hash:
        khqr = KHQR(BAKONG_TOKEN)
        status = khqr.check_payment(md5_hash)
        status = khqr.check_payment(md5_hash)
        if status == "PAID":
            product = get_product(product_id)
            if product:
                return send_file(product['file_path'], as_attachment=True)
            return 'Product not found', 404
        else:
            return 'Payment not verified', 403
    return 'No payment initiated', 403

@login_required
@app.route('/admin')
def admin():
    products = get_products()
    return render_template('admin.html', products=products)

@login_required
@app.route('/admin/add', methods=['GET', 'POST'])
def add_product_route():
    if request.method == 'POST':
        name = request.form['name']
        price = float(request.form['price'])
        file = request.files['file']
        image = request.files['image']
        
        if file and image:
            file_filename = secure_filename(file.filename)
            image_filename = secure_filename(image.filename)
            file_path = os.path.join(app.config['UPLOAD_FOLDER'], file_filename)
            image_path = os.path.join(app.config['UPLOAD_FOLDER'], image_filename)
            file.save(file_path)
            image.save(image_path)
            
            add_product(name, price, file_path, image_path)
            flash('Product added successfully!')
            return redirect('/admin')
    return render_template('add_product.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
            session['logged_in'] = True
            return redirect('/admin')
        else:
            flash('Invalid credentials')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    session.pop('logged_in', None)
    return redirect('/')

if __name__ == '__main__':
    app.run(debug=True)
