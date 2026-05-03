import os
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
import sqlite3
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.secret_key = 'emir_gizli_anahtar'

UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

ADMIN_USER = "admin"
ADMIN_PASS = "1234"

def init_db():
    conn = sqlite3.connect('faunapedia.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS animals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL,
            name TEXT NOT NULL,
            short_desc TEXT NOT NULL,
            long_desc TEXT NOT NULL,
            image_path TEXT NOT NULL
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    ''')
    conn.commit()
    conn.close()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/animals')
def get_animals():
    conn = sqlite3.connect('faunapedia.db')
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    try:
        cursor.execute('SELECT * FROM animals ORDER BY id DESC')
        animals = [dict(row) for row in cursor.fetchall()]
    except Exception as e:
        animals = []
    conn.close()
    return jsonify(animals)

@app.route('/hayvan/<int:animal_id>')
def animal_page(animal_id):
    conn = sqlite3.connect('faunapedia.db')
    conn.row_factory = sqlite3.Row
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM animals WHERE id = ?', (animal_id,))
    animal = cursor.fetchone()
    conn.close()
    if animal:
        return render_template('animal.html', animal=animal)
    return "Hayvan bulunamadı.", 404

@app.route('/api/register', methods=['POST'])
def register():
    data = request.json
    conn = sqlite3.connect('faunapedia.db')
    cursor = conn.cursor()
    try:
        cursor.execute('INSERT INTO users (username, password) VALUES (?, ?)', (data['username'], data['password']))
        conn.commit()
        return jsonify({'success': 'Kayıt başarılı! Giriş yapabilirsiniz.'}), 201
    except sqlite3.IntegrityError:
        return jsonify({'error': 'Bu kullanıcı adı zaten alınmış.'}), 400
    finally:
        conn.close()

@app.route('/api/login', methods=['POST'])
def user_login():
    data = request.json
    conn = sqlite3.connect('faunapedia.db')
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM users WHERE username = ? AND password = ?', (data['username'], data['password']))
    user = cursor.fetchone()
    conn.close()
    if user:
        return jsonify({'success': 'Giriş başarılı!', 'username': data['username']}), 200
    else:
        return jsonify({'error': 'Hatalı kullanıcı adı veya şifre.'}), 401

@app.route('/admin', methods=['GET', 'POST'])
def admin():
    if request.method == 'POST':
        if request.form.get('username') == ADMIN_USER and request.form.get('password') == ADMIN_PASS:
            session['admin_logged_in'] = True
            return redirect(url_for('admin'))
        else:
            return render_template('admin.html', error="Hatalı giriş.", logged_in=False)
    return render_template('admin.html', logged_in=session.get('admin_logged_in', False))

@app.route('/admin/logout')
def logout():
    session.pop('admin_logged_in', None)
    return redirect(url_for('admin'))

@app.route('/admin/add_animal', methods=['POST'])
def add_animal():
    if not session.get('admin_logged_in'):
        return jsonify({'error': 'Yetkisiz erişim'}), 401
    category = request.form.get('category')
    name = request.form.get('name')
    short_desc = request.form.get('short_desc')
    long_desc = request.form.get('long_desc')
    file = request.files.get('image')

    if not file or file.filename == '':
        return jsonify({'error': 'Görsel gerekli!'}), 400

    filename = secure_filename(file.filename)
    filepath = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(filepath)
    db_image_path = f"uploads/{filename}"

    conn = sqlite3.connect('faunapedia.db')
    cursor = conn.cursor()
    cursor.execute('''
        INSERT INTO animals (category, name, short_desc, long_desc, image_path) 
        VALUES (?, ?, ?, ?, ?)
    ''', (category, name, short_desc, long_desc, db_image_path))
    conn.commit()
    conn.close()
    return jsonify({'success': 'Başarıyla eklendi!'})

# YENİ EKLENEN: SİLME İŞLEMİ
@app.route('/admin/delete_animal/<int:animal_id>', methods=['DELETE'])
def delete_animal(animal_id):
    if not session.get('admin_logged_in'):
        return jsonify({'error': 'Yetkisiz erişim'}), 401
        
    conn = sqlite3.connect('faunapedia.db')
    cursor = conn.cursor()
    
    # Görseli bulup dosyayı silme
    cursor.execute('SELECT image_path FROM animals WHERE id = ?', (animal_id,))
    animal = cursor.fetchone()
    
    if animal:
        image_full_path = os.path.join('static', animal[0])
        if os.path.exists(image_full_path):
            os.remove(image_full_path) # Klasördeki resmi siler
            
        cursor.execute('DELETE FROM animals WHERE id = ?', (animal_id,))
        conn.commit()
        conn.close()
        return jsonify({'success': 'Hayvan silindi.'})
        
    conn.close()
    return jsonify({'error': 'Hayvan bulunamadı.'}), 404

if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5000)