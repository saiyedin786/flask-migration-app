"""
On-Premises Monolithic Flask Application
=========================================
This app simulates a typical on-prem workload before AWS migration:
  - SQLite database  →  will migrate to AWS RDS (PostgreSQL/MySQL)
  - Local file uploads →  will migrate to AWS S3
  - Single-server deploy → will migrate to EC2 / Elastic Beanstalk / ECS

Run locally:
    pip install -r requirements.txt
    python app.py
"""

import os
import uuid

from flask import Flask, jsonify, render_template, request, send_from_directory
from werkzeug.utils import secure_filename

from config import Config
from models import FileRecord, Note, Product, User, db

app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)


def allowed_file(filename):
    return (
        '.' in filename
        and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']
    )


# ── Initialise DB ────────────────────────────────────────────────────────────

_db_ready = False

@app.before_request
def ensure_tables():
    global _db_ready
    if not _db_ready:
        db.create_all()
        _db_ready = True


# ── UI Pages ─────────────────────────────────────────────────────────────────

@app.route('/')
def index():
    return render_template('index.html')


@app.route('/users-page')
def users_page():
    return render_template('users.html')


@app.route('/products-page')
def products_page():
    return render_template('products.html')


@app.route('/files-page')
def files_page():
    return render_template('files.html')


@app.route('/notes-page')
def notes_page():
    return render_template('notes.html')


# ── Health Check ─────────────────────────────────────────────────────────────

@app.route('/health')
def health():
    return jsonify({
        'status': 'healthy',
        'app': 'migration-demo',
        'database': 'sqlite (on-prem)',
        'storage': 'local filesystem (on-prem)',
    })


# ── Users API ────────────────────────────────────────────────────────────────

@app.route('/api/users', methods=['GET'])
def get_users():
    return jsonify([u.to_dict() for u in User.query.order_by(User.id).all()])


@app.route('/api/users/<int:uid>', methods=['GET'])
def get_user(uid):
    return jsonify(User.query.get_or_404(uid).to_dict())


@app.route('/api/users', methods=['POST'])
def create_user():
    data = request.get_json(force=True)
    if not data or not data.get('name') or not data.get('email'):
        return jsonify({'error': 'name and email are required'}), 400
    if User.query.filter_by(email=data['email']).first():
        return jsonify({'error': 'email already registered'}), 409
    user = User(name=data['name'], email=data['email'], role=data.get('role', 'viewer'))
    db.session.add(user)
    db.session.commit()
    return jsonify(user.to_dict()), 201


@app.route('/api/users/<int:uid>', methods=['PUT'])
def update_user(uid):
    user = User.query.get_or_404(uid)
    data = request.get_json(force=True)
    if data.get('name'):
        user.name = data['name']
    if data.get('email'):
        user.email = data['email']
    if data.get('role'):
        user.role = data['role']
    db.session.commit()
    return jsonify(user.to_dict())


@app.route('/api/users/<int:uid>', methods=['DELETE'])
def delete_user(uid):
    user = User.query.get_or_404(uid)
    db.session.delete(user)
    db.session.commit()
    return jsonify({'message': f'User {uid} deleted'})


# ── Products API ─────────────────────────────────────────────────────────────

@app.route('/api/products', methods=['GET'])
def get_products():
    return jsonify([p.to_dict() for p in Product.query.order_by(Product.id).all()])


@app.route('/api/products/<int:pid>', methods=['GET'])
def get_product(pid):
    return jsonify(Product.query.get_or_404(pid).to_dict())


@app.route('/api/products', methods=['POST'])
def create_product():
    data = request.get_json(force=True)
    if not data or not data.get('name') or data.get('price') is None:
        return jsonify({'error': 'name and price are required'}), 400
    product = Product(
        name=data['name'],
        description=data.get('description', ''),
        price=float(data['price']),
        stock=int(data.get('stock', 0)),
        category=data.get('category', 'General'),
    )
    db.session.add(product)
    db.session.commit()
    return jsonify(product.to_dict()), 201


@app.route('/api/products/<int:pid>', methods=['PUT'])
def update_product(pid):
    product = Product.query.get_or_404(pid)
    data = request.get_json(force=True)
    for field in ('name', 'description', 'category'):
        if data.get(field) is not None:
            setattr(product, field, data[field])
    if data.get('price') is not None:
        product.price = float(data['price'])
    if data.get('stock') is not None:
        product.stock = int(data['stock'])
    db.session.commit()
    return jsonify(product.to_dict())


@app.route('/api/products/<int:pid>', methods=['DELETE'])
def delete_product(pid):
    product = Product.query.get_or_404(pid)
    db.session.delete(product)
    db.session.commit()
    return jsonify({'message': f'Product {pid} deleted'})


# ── Notes API ────────────────────────────────────────────────────────────────

@app.route('/api/notes', methods=['GET'])
def get_notes():
    return jsonify([n.to_dict() for n in Note.query.order_by(Note.id).all()])


@app.route('/api/notes/<int:nid>', methods=['GET'])
def get_note(nid):
    return jsonify(Note.query.get_or_404(nid).to_dict())


@app.route('/api/notes', methods=['POST'])
def create_note():
    data = request.get_json(force=True)
    if not data or not data.get('title') or not data.get('content'):
        return jsonify({'error': 'title and content are required'}), 400
    note = Note(title=data['title'], content=data['content'], user_id=data.get('user_id'))
    db.session.add(note)
    db.session.commit()
    return jsonify(note.to_dict()), 201


@app.route('/api/notes/<int:nid>', methods=['PUT'])
def update_note(nid):
    note = Note.query.get_or_404(nid)
    data = request.get_json(force=True)
    if data.get('title'):
        note.title = data['title']
    if data.get('content'):
        note.content = data['content']
    db.session.commit()
    return jsonify(note.to_dict())


@app.route('/api/notes/<int:nid>', methods=['DELETE'])
def delete_note(nid):
    note = Note.query.get_or_404(nid)
    db.session.delete(note)
    db.session.commit()
    return jsonify({'message': f'Note {nid} deleted'})


# ── Files API ────────────────────────────────────────────────────────────────
#
# ON-PREM:  files saved to  uploads/  folder on the same machine.
# AWS:      swap save/retrieve logic with boto3 S3 calls.
#           The FileRecord model keeps the same schema — only storage_path
#           changes from a filesystem path to an S3 object key.

@app.route('/api/files', methods=['GET'])
def list_files():
    return jsonify([f.to_dict() for f in FileRecord.query.order_by(FileRecord.id).all()])


@app.route('/api/files/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return jsonify({'error': 'No file part in the request'}), 400
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    if not allowed_file(file.filename):
        return jsonify({'error': 'File type not allowed'}), 415

    original_name = secure_filename(file.filename)
    ext = original_name.rsplit('.', 1)[1].lower() if '.' in original_name else ''
    unique_name = f"{uuid.uuid4().hex}.{ext}" if ext else uuid.uuid4().hex

    # ON-PREM: write to local disk
    save_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_name)
    file.save(save_path)
    file_size = os.path.getsize(save_path)

    record = FileRecord(
        filename=unique_name,
        original_name=original_name,
        file_size=file_size,
        content_type=file.content_type,
        storage_path=save_path,   # ON-PREM: local path | AWS: S3 key
    )
    db.session.add(record)
    db.session.commit()
    return jsonify(record.to_dict()), 201


@app.route('/api/files/<int:fid>/download', methods=['GET'])
def download_file(fid):
    record = FileRecord.query.get_or_404(fid)
    # ON-PREM: serve from local filesystem
    return send_from_directory(
        os.path.abspath(app.config['UPLOAD_FOLDER']),
        record.filename,
        as_attachment=True,
        download_name=record.original_name,
    )


@app.route('/api/files/<int:fid>', methods=['DELETE'])
def delete_file(fid):
    record = FileRecord.query.get_or_404(fid)
    # ON-PREM: remove from local disk
    try:
        os.remove(record.storage_path)
    except FileNotFoundError:
        pass
    db.session.delete(record)
    db.session.commit()
    return jsonify({'message': f'File {fid} deleted'})


# ── Entry Point ──────────────────────────────────────────────────────────────

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, host='0.0.0.0', port=5000)
