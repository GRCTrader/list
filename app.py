from flask import Flask, render_template, jsonify, request, session, redirect, url_for
from flask_cors import CORS
import sqlite3
import csv
from datetime import datetime, date
import os
from difflib import SequenceMatcher
from functools import wraps

app = Flask(__name__)
# Use environment variable for secret key, fallback to default
app.secret_key = os.environ.get('SECRET_KEY', 'sommerro-wine-inventory-secret-key-1931')
CORS(app)

# Admin credentials - can be overridden with environment variables
ADMIN_USERNAME = os.environ.get('ADMIN_USERNAME', 'king')
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', '1931')

# Database path - use environment variable or default
DB_PATH = os.environ.get('DATABASE_URL', 'wine_inventory.db')
# Remove sqlite:// prefix if present (for compatibility)
if DB_PATH.startswith('sqlite:///'):
    DB_PATH = DB_PATH.replace('sqlite:///', '')

# CSV file path - master file
CSV_FILE_PATH = os.environ.get('CSV_FILE_PATH', 'Wine by location October 2025 - EH.csv')

def init_db():
    """Initialize the database with tables"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Wines table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS wines (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT,
            name TEXT NOT NULL,
            vintage TEXT,
            size TEXT,
            price TEXT,
            selling_price TEXT,
            initial_stock INTEGER DEFAULT 0,
            current_stock INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(name, vintage, size)
        )
    ''')
    
    # Transactions table (tracks daily sales and additions)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS transactions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            wine_id INTEGER,
            transaction_date DATE DEFAULT CURRENT_DATE,
            amount_change INTEGER NOT NULL,
            transaction_type TEXT CHECK(transaction_type IN ('sold', 'added', 'adjusted')),
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (wine_id) REFERENCES wines(id)
        )
    ''')
    
    # Daily snapshots table (for rollback capability)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS daily_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            snapshot_date DATE UNIQUE NOT NULL,
            snapshot_data TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Index for faster lookups
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_transactions_date ON transactions(transaction_date)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_transactions_wine ON transactions(wine_id)')
    
    conn.commit()
    conn.close()

def get_db_connection():
    """Get database connection"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def login_required(f):
    """Decorator to require login for certain endpoints"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('logged_in'):
            return jsonify({'error': 'Authentication required. Please log in.'}), 401
        return f(*args, **kwargs)
    return decorated_function

@app.route('/api/login', methods=['POST'])
def login():
    """Admin login endpoint"""
    data = request.json
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()
    
    if username == ADMIN_USERNAME and password == ADMIN_PASSWORD:
        session['logged_in'] = True
        session['username'] = username
        return jsonify({'message': 'Login successful', 'authenticated': True})
    else:
        return jsonify({'error': 'Invalid credentials'}), 401

@app.route('/api/logout', methods=['POST'])
def logout():
    """Admin logout endpoint"""
    session.pop('logged_in', None)
    session.pop('username', None)
    return jsonify({'message': 'Logged out successfully'})

@app.route('/api/auth-status', methods=['GET'])
def auth_status():
    """Check if user is authenticated"""
    return jsonify({
        'authenticated': session.get('logged_in', False),
        'username': session.get('username', None)
    })

@app.route('/')
def index():
    """Serve the main web interface"""
    return render_template('index.html')

@app.route('/api/wines', methods=['GET'])
def get_wines():
    """Get all wines with optional filters - includes calculated current stock"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Get filters from query parameters
    category = request.args.get('category')
    low_stock_only = request.args.get('low_stock', 'false').lower() == 'true'
    search = request.args.get('search', '')
    
    query = 'SELECT * FROM wines WHERE 1=1'
    params = []
    
    if category:
        query += ' AND category = ?'
        params.append(category)
    
    if search:
        query += ' AND (name LIKE ? OR category LIKE ?)'
        params.extend([f'%{search}%', f'%{search}%'])
    
    query += ' ORDER BY category, name'
    
    wines = cursor.execute(query, params).fetchall()
    
    # Calculate actual current stock for each wine (includes transactions)
    wines_with_stock = []
    for wine in wines:
        wine_dict = dict(wine)
        calculated_stock = calculate_current_stock(wine['id'])
        wine_dict['current_stock'] = calculated_stock
        
        # Apply low stock filter if requested
        if low_stock_only and not (1 <= calculated_stock <= 5):
            continue
        
        wines_with_stock.append(wine_dict)
    
    conn.close()
    
    return jsonify(wines_with_stock)

@app.route('/api/wines/<int:wine_id>', methods=['GET'])
def get_wine(wine_id):
    """Get a specific wine by ID with calculated stock"""
    conn = get_db_connection()
    wine = conn.execute('SELECT * FROM wines WHERE id = ?', (wine_id,)).fetchone()
    conn.close()
    
    if wine is None:
        return jsonify({'error': 'Wine not found'}), 404
    
    wine_dict = dict(wine)
    wine_dict['current_stock'] = calculate_current_stock(wine_id)
    return jsonify(wine_dict)

def calculate_current_stock(wine_id, as_of_date=None):
    """Calculate current stock: initial_stock + sum of transactions up to date"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    wine = cursor.execute('SELECT * FROM wines WHERE id = ?', (wine_id,)).fetchone()
    if wine is None:
        conn.close()
        return None
    
    # sqlite3.Row supports dict-like access but not .get()
    # Try to get initial_stock, fallback to current_stock, then 0
    wine_dict = dict(wine)
    initial_stock = wine_dict.get('initial_stock', wine_dict.get('current_stock', 0))
    
    # Calculate sum of transactions up to date
    if as_of_date:
        query = '''
            SELECT COALESCE(SUM(amount_change), 0) as total_change 
            FROM transactions 
            WHERE wine_id = ? AND transaction_date <= ?
        '''
        result = cursor.execute(query, (wine_id, as_of_date)).fetchone()
    else:
        query = '''
            SELECT COALESCE(SUM(amount_change), 0) as total_change 
            FROM transactions 
            WHERE wine_id = ?
        '''
        result = cursor.execute(query, (wine_id,)).fetchone()
    
    total_change = result['total_change'] if result else 0
    conn.close()
    return initial_stock + total_change

def create_daily_snapshot():
    """Create a snapshot of current stock for rollback purposes"""
    import json
    import time
    
    # Add a small delay to avoid database locking issues
    time.sleep(0.1)
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    today = date.today().isoformat()
    
    # Get all wines with their current stock (from wines table, already updated)
    wines = cursor.execute('SELECT id, initial_stock, current_stock FROM wines').fetchall()
    snapshot_data = {}
    
    for wine in wines:
        wine_dict = dict(wine)
        # Use current_stock from wines table (already calculated)
        snapshot_data[wine['id']] = wine_dict.get('current_stock', 0)
    
    cursor.execute(
        '''INSERT OR REPLACE INTO daily_snapshots (snapshot_date, snapshot_data)
           VALUES (?, ?)''',
        (today, json.dumps(snapshot_data))
    )
    
    conn.commit()
    conn.close()

@app.route('/api/wines/<int:wine_id>/transaction', methods=['POST'])
@login_required
def record_transaction(wine_id):
    """Record a transaction (sold or added bottles)"""
    try:
        data = request.json
        if not data:
            return jsonify({'error': 'No data provided'}), 400
            
        amount = data.get('amount')
        transaction_type = data.get('type', 'sold')  # 'sold', 'added', or 'adjusted'
        notes = data.get('notes', '')
        transaction_date = data.get('date', date.today().isoformat())
        
        if amount is None:
            return jsonify({'error': 'Amount is required'}), 400
        
        try:
            amount = int(amount)
        except (ValueError, TypeError):
            return jsonify({'error': 'Amount must be a number'}), 400
        
        if transaction_type not in ['sold', 'added', 'adjusted']:
            return jsonify({'error': 'Transaction type must be sold, added, or adjusted'}), 400
        
        # Retry logic for database locking
        max_retries = 3
        retry_delay = 0.1
        
        for attempt in range(max_retries):
            try:
                conn = get_db_connection()
                cursor = conn.cursor()
                
                # Verify wine exists
                wine = cursor.execute('SELECT * FROM wines WHERE id = ?', (wine_id,)).fetchone()
                if wine is None:
                    conn.close()
                    return jsonify({'error': 'Wine not found'}), 404
                
                # For 'sold', amount should be negative; for 'added', positive
                if transaction_type == 'sold':
                    amount_change = -abs(amount)
                elif transaction_type == 'added':
                    amount_change = abs(amount)
                else:  # adjusted
                    amount_change = amount
                
                # Record transaction
                cursor.execute(
                    '''INSERT INTO transactions (wine_id, transaction_date, amount_change, transaction_type, notes)
                       VALUES (?, ?, ?, ?, ?)''',
                    (wine_id, transaction_date, amount_change, transaction_type, notes)
                )
                
                # Update current stock in wines table (for quick access)
                current_calculated = calculate_current_stock(wine_id)
                cursor.execute(
                    'UPDATE wines SET current_stock = ? WHERE id = ?',
                    (current_calculated, wine_id)
                )
                
                conn.commit()
                conn.close()
                
                # Create daily snapshot (after closing main connection)
                try:
                    create_daily_snapshot()
                except Exception as e:
                    print(f"Warning: Could not create daily snapshot: {e}")
                
                # Update CSV file with new stock amounts (non-blocking)
                try:
                    export_to_csv()
                except Exception as e:
                    print(f"Warning: Could not export to CSV: {e}")
                
                return jsonify({
                    'message': 'Transaction recorded successfully',
                    'wine_id': wine_id,
                    'amount_change': amount_change,
                    'new_stock': current_calculated,
                    'transaction_type': transaction_type
                })
                
            except sqlite3.OperationalError as e:
                if 'locked' in str(e).lower() and attempt < max_retries - 1:
                    conn.close()
                    import time
                    time.sleep(retry_delay * (attempt + 1))
                    continue
                else:
                    if conn:
                        conn.close()
                    raise
                    
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': f'Server error: {str(e)}'}), 500

@app.route('/api/wines/<int:wine_id>/stock', methods=['PUT'])
@login_required
def update_stock(wine_id):
    """Update stock - uses transaction system"""
    data = request.json
    new_stock = data.get('stock')
    notes = data.get('notes', '')
    
    if new_stock is None:
        return jsonify({'error': 'Stock amount is required'}), 400
    
    try:
        new_stock = int(new_stock)
    except ValueError:
        return jsonify({'error': 'Stock must be a number'}), 400
    
    conn = get_db_connection()
    wine = conn.execute('SELECT * FROM wines WHERE id = ?', (wine_id,)).fetchone()
    if wine is None:
        conn.close()
        return jsonify({'error': 'Wine not found'}), 404
    
    current_stock = calculate_current_stock(wine_id)
    difference = new_stock - current_stock
    
    if difference == 0:
        conn.close()
        return jsonify({'message': 'No change needed', 'current_stock': current_stock})
    
    # Record as adjusted transaction
    transaction_date = date.today().isoformat()
    amount_change = difference
    transaction_type = 'adjusted'
    
    cursor = conn.cursor()
    
    # Record transaction
    cursor.execute(
        '''INSERT INTO transactions (wine_id, transaction_date, amount_change, transaction_type, notes)
           VALUES (?, ?, ?, ?, ?)''',
        (wine_id, transaction_date, amount_change, transaction_type, notes)
    )
    
    # Calculate new stock (sum all transactions)
    cursor.execute(
        'SELECT COALESCE(SUM(amount_change), 0) as total_change FROM transactions WHERE wine_id = ?',
        (wine_id,)
    )
    result = cursor.fetchone()
    total_change = result['total_change'] if result else 0
    
    # Get initial stock
    initial_stock = 0
    try:
        initial_stock = wine['initial_stock'] if 'initial_stock' in dict(wine).keys() else wine['current_stock']
    except:
        initial_stock = wine['current_stock']
    
    new_stock = initial_stock + total_change
    
    # Update current stock in wines table
    cursor.execute(
        'UPDATE wines SET current_stock = ? WHERE id = ?',
        (new_stock, wine_id)
    )
    
    conn.commit()
    conn.close()
    
    # Create daily snapshot (after closing main connection)
    create_daily_snapshot()
    
    # Update CSV file with new stock amounts
    export_to_csv()
    
    return jsonify({
        'message': 'Stock updated successfully',
        'wine_id': wine_id,
        'amount_change': amount_change,
        'new_stock': new_stock,
        'transaction_type': transaction_type
    })

@app.route('/api/wines/search-fuzzy', methods=['GET'])
def fuzzy_search_wines():
    """Search wines with exact/substring and prefix matching (case-insensitive, precise)"""
    query = request.args.get('q', '').strip()
    limit = int(request.args.get('limit', 20))
    
    if not query:
        return jsonify([])
    
    conn = get_db_connection()
    all_wines = conn.execute('SELECT * FROM wines').fetchall()
    conn.close()
    
    query_lower = query.lower()
    exact_matches = []
    prefix_matches = []
    category_prefix_matches = []
    
    for wine in all_wines:
        name = (wine['name'] or '').lower()
        category = (wine['category'] or '').lower()
        
        # Priority 1: Exact substring match in name (case-insensitive)
        # Example: "gelblack" finds "Schloss Johannisberg Riesling Gelblack"
        # This is the most specific match
        if query_lower in name:
            exact_matches.append(dict(wine))
            continue
        
        # Priority 2: Prefix match - name starts with query (case-insensitive)
        # Example: "her" finds "Hermas", "Hermos" but NOT "Aher" or "Whatever"
        # Only matches if the name begins with the query
        if name.startswith(query_lower):
            prefix_matches.append(dict(wine))
            continue
        
        # Priority 3: Category prefix match (if no name matches)
        if category and category.startswith(query_lower):
            category_prefix_matches.append(dict(wine))
            continue
    
    # Combine results: exact first, then prefix, then category prefix
    # Sort each group alphabetically by name
    exact_matches.sort(key=lambda x: x['name'].lower())
    prefix_matches.sort(key=lambda x: x['name'].lower())
    category_prefix_matches.sort(key=lambda x: x['name'].lower())
    
    # Return combined results
    results = exact_matches + prefix_matches + category_prefix_matches
    return jsonify(results[:limit])

@app.route('/api/wines/<int:wine_id>/history', methods=['GET'])
def get_wine_history(wine_id):
    """Get transaction history for a wine"""
    conn = get_db_connection()
    
    # Get wine info
    wine = conn.execute('SELECT * FROM wines WHERE id = ?', (wine_id,)).fetchone()
    if wine is None:
        conn.close()
        return jsonify({'error': 'Wine not found'}), 404
    
    # Get transactions
    transactions = conn.execute('''
        SELECT * FROM transactions 
        WHERE wine_id = ? 
        ORDER BY transaction_date DESC, created_at DESC
    ''', (wine_id,)).fetchall()
    
    conn.close()
    
    return jsonify({
        'wine': dict(wine),
        'transactions': [dict(t) for t in transactions],
        'current_stock': calculate_current_stock(wine_id)
    })

@app.route('/api/wines/rollback', methods=['POST'])
@login_required
def rollback_to_date():
    """Rollback inventory to a specific date"""
    data = request.json
    target_date = data.get('date')
    
    if not target_date:
        return jsonify({'error': 'Date is required'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Get snapshot for that date
    snapshot = cursor.execute(
        'SELECT * FROM daily_snapshots WHERE snapshot_date = ?',
        (target_date,)
    ).fetchone()
    
    if not snapshot:
        conn.close()
        return jsonify({'error': f'No snapshot found for date {target_date}'}), 404
    
    import json
    snapshot_data = json.loads(snapshot['snapshot_data'])
    
    # Delete all transactions after that date
    cursor.execute(
        'DELETE FROM transactions WHERE transaction_date > ?',
        (target_date,)
    )
    
    # Update all wines to their snapshot stock levels
    for wine_id, stock in snapshot_data.items():
        cursor.execute(
            'UPDATE wines SET current_stock = ? WHERE id = ?',
            (stock, wine_id)
        )
    
    # Create new snapshot
    create_daily_snapshot()
    
    conn.commit()
    conn.close()
    
    return jsonify({
        'message': f'Rolled back to {target_date}',
        'date': target_date,
        'wines_updated': len(snapshot_data)
    })

@app.route('/api/snapshots', methods=['GET'])
def get_snapshots():
    """Get list of available snapshots (dates)"""
    conn = get_db_connection()
    snapshots = conn.execute(
        'SELECT snapshot_date, created_at FROM daily_snapshots ORDER BY snapshot_date DESC'
    ).fetchall()
    conn.close()
    
    return jsonify([{'date': s['snapshot_date'], 'created_at': s['created_at']} for s in snapshots])

@app.route('/api/report/low-stock', methods=['GET'])
def get_low_stock_report():
    """Get report of wines with low stock (1-5 bottles) - uses calculated stock"""
    conn = get_db_connection()
    all_wines = conn.execute('SELECT * FROM wines ORDER BY category, name').fetchall()
    conn.close()
    
    low_stock_wines = []
    for wine in all_wines:
        calculated_stock = calculate_current_stock(wine['id'])
        if 1 <= calculated_stock <= 5:
            wine_dict = dict(wine)
            wine_dict['current_stock'] = calculated_stock
            low_stock_wines.append(wine_dict)
    
    low_stock_wines.sort(key=lambda x: (x['current_stock'], x.get('category', ''), x.get('name', '')))
    
    return jsonify(low_stock_wines)

@app.route('/api/report/daily', methods=['GET'])
def get_daily_report():
    """Get daily report showing what needs refilling and low stock - uses calculated stock"""
    date = request.args.get('date', datetime.now().strftime('%Y-%m-%d'))
    
    conn = get_db_connection()
    all_wines = conn.execute('SELECT * FROM wines ORDER BY category, name').fetchall()
    conn.close()
    
    out_of_stock = []
    low_stock = []
    
    for wine in all_wines:
        calculated_stock = calculate_current_stock(wine['id'], date) if date != datetime.now().strftime('%Y-%m-%d') else calculate_current_stock(wine['id'])
        wine_dict = dict(wine)
        wine_dict['current_stock'] = calculated_stock
        
        if calculated_stock == 0:
            out_of_stock.append(wine_dict)
        elif 1 <= calculated_stock <= 5:
            low_stock.append(wine_dict)
    
    # Sort safely handling None values
    out_of_stock.sort(key=lambda x: (str(x.get('category') or ''), str(x.get('name') or '')))
    low_stock.sort(key=lambda x: (x['current_stock'], str(x.get('category') or ''), str(x.get('name') or '')))
    
    # Get transactions for this date to show what was changed
    conn = get_db_connection()
    transactions = conn.execute('''
        SELECT t.*, w.name, w.category, w.vintage, w.size
        FROM transactions t
        JOIN wines w ON t.wine_id = w.id
        WHERE t.transaction_date = ?
        ORDER BY t.created_at DESC
    ''', (date,)).fetchall()
    conn.close()
    
    # Calculate transaction summary
    total_added = sum(t['amount_change'] for t in transactions if t['amount_change'] > 0)
    total_sold = abs(sum(t['amount_change'] for t in transactions if t['amount_change'] < 0))
    wines_updated = len(set(t['wine_id'] for t in transactions))
    
    return jsonify({
        'date': date,
        'out_of_stock': out_of_stock,
        'low_stock': low_stock,
        'transactions': [dict(t) for t in transactions],
        'summary': {
            'out_of_stock_count': len(out_of_stock),
            'low_stock_count': len(low_stock),
            'total_transactions': len(transactions),
            'wines_updated': wines_updated,
            'bottles_added': total_added,
            'bottles_sold': total_sold,
            'net_change': total_added - total_sold
        }
    })

@app.route('/api/report/transactions', methods=['GET'])
def get_daily_transactions():
    """Get all transactions for a specific date - shows what was changed"""
    transaction_date = request.args.get('date', date.today().isoformat())
    
    conn = get_db_connection()
    
    # Get all transactions for the date
    transactions = conn.execute('''
        SELECT t.*, w.name, w.category, w.vintage, w.size, w.current_stock
        FROM transactions t
        JOIN wines w ON t.wine_id = w.id
        WHERE t.transaction_date = ?
        ORDER BY t.created_at DESC
    ''', (transaction_date,)).fetchall()
    
    conn.close()
    
    # Calculate summary
    total_added = sum(t['amount_change'] for t in transactions if t['amount_change'] > 0)
    total_sold = abs(sum(t['amount_change'] for t in transactions if t['amount_change'] < 0))
    
    # Get unique wines affected
    wines_affected = len(set(t['wine_id'] for t in transactions))
    
    return jsonify({
        'date': transaction_date,
        'transactions': [dict(t) for t in transactions],
        'summary': {
            'total_transactions': len(transactions),
            'total_added': total_added,
            'total_sold': total_sold,
            'net_change': total_added - total_sold,
            'wines_affected': wines_affected
        }
    })

@app.route('/api/wines/empty', methods=['GET'])
def get_empty_wines():
    """Get all wines with 0 stock"""
    conn = get_db_connection()
    all_wines = conn.execute('SELECT * FROM wines ORDER BY category, name').fetchall()
    conn.close()
    
    empty_wines = []
    for wine in all_wines:
        calculated_stock = calculate_current_stock(wine['id'])
        if calculated_stock == 0:
            wine_dict = dict(wine)
            wine_dict['current_stock'] = 0
            empty_wines.append(wine_dict)
    
    empty_wines.sort(key=lambda x: (str(x.get('category') or ''), str(x.get('name') or '')))
    return jsonify(empty_wines)

@app.route('/api/wines/<int:wine_id>', methods=['DELETE'])
@login_required
def delete_wine(wine_id):
    """Delete a wine from the system"""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # Get wine info before deleting
    wine = cursor.execute('SELECT * FROM wines WHERE id = ?', (wine_id,)).fetchone()
    if wine is None:
        conn.close()
        return jsonify({'error': 'Wine not found'}), 404
    
    wine_dict = dict(wine)
    
    # Delete all transactions for this wine
    cursor.execute('DELETE FROM transactions WHERE wine_id = ?', (wine_id,))
    
    # Delete the wine
    cursor.execute('DELETE FROM wines WHERE id = ?', (wine_id,))
    
    conn.commit()
    conn.close()
    
    # Update CSV file (remove deleted wine)
    export_to_csv()
    
    return jsonify({
        'message': 'Wine deleted successfully',
        'deleted_wine': wine_dict
    })

@app.route('/api/categories', methods=['GET'])
def get_categories():
    """Get all unique categories"""
    conn = get_db_connection()
    categories = conn.execute('SELECT DISTINCT category FROM wines WHERE category IS NOT NULL ORDER BY category').fetchall()
    conn.close()
    
    return jsonify([cat['category'] for cat in categories])

@app.route('/api/import-csv', methods=['POST'])
@login_required
def import_csv():
    """Import wines from CSV file"""
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400
    
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400
    
    conn = get_db_connection()
    cursor = conn.cursor()
    
    imported = 0
    updated = 0
    errors = []
    
    try:
        # Read CSV file
        csv_data = file.read().decode('utf-8')
        lines = csv_data.splitlines()
        
        # Check first line to get column names
        first_line = lines[0] if lines else ''
        # Handle empty first column name - CSV has empty header for category
        reader = csv.DictReader(lines)
        
        for row in reader:
            try:
                # Try to get category from first column (might be empty string or first unnamed column)
                category = None
                for key in row.keys():
                    if key == '' or key.startswith('Unnamed'):
                        category = row[key].strip() if row[key] else None
                        break
                # If not found in empty column, try common category column names
                if not category:
                    category = row.get('Category', '').strip() or None
                name = row.get('Name', '').strip()
                vintage = row.get('Vintage', '').strip() or None
                size = row.get('Size', '').strip() or None
                price = row.get('In ex mva', '').strip() or None
                selling_price = row.get('Selling Price', '').strip() or None
                
                # Get amount, handle empty values
                amount_str = row.get('Amount', '').strip()
                amount = int(amount_str) if amount_str and amount_str.isdigit() else 0
                
                if not name:
                    continue
                
                # Check if wine exists
                existing = cursor.execute(
                    'SELECT id FROM wines WHERE name = ? AND vintage = ? AND size = ?',
                    (name, vintage, size)
                ).fetchone()
                
                if existing:
                    # Update existing wine - only update initial_stock if it wasn't set before
                    cursor.execute(
                        '''UPDATE wines SET initial_stock = COALESCE(initial_stock, ?), 
                            current_stock = ?, category = ?, price = ?, selling_price = ? 
                            WHERE id = ?''',
                        (amount, amount, category, price, selling_price, existing['id'])
                    )
                    updated += 1
                else:
                    # Insert new wine - set both initial and current to amount
                    cursor.execute(
                        '''INSERT INTO wines (category, name, vintage, size, price, selling_price, initial_stock, current_stock)
                           VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
                        (category, name, vintage, size, price, selling_price, amount, amount)
                    )
                    imported += 1
                    
            except Exception as e:
                errors.append(f"Error processing {row.get('Name', 'Unknown')}: {str(e)}")
        
        conn.commit()
        conn.close()
        
        # Create initial snapshot after import
        create_daily_snapshot()
        
        return jsonify({
            'message': 'CSV imported successfully',
            'imported': imported,
            'updated': updated,
            'errors': errors
        })
        
    except Exception as e:
        if conn:
            conn.close()
        return jsonify({'error': f'Failed to import CSV: {str(e)}'}), 500

def auto_import_csv_from_file():
    """Auto-import CSV file on startup"""
    if not os.path.exists(CSV_FILE_PATH):
        print(f"CSV file not found: {CSV_FILE_PATH}")
        return False
    
    try:
        with open(CSV_FILE_PATH, 'r', encoding='utf-8') as file:
            conn = get_db_connection()
            cursor = conn.cursor()
            
            imported = 0
            updated = 0
            
            csv_data = file.read()
            lines = csv_data.splitlines()
            reader = csv.DictReader(lines)
            
            for row in reader:
                try:
                    # Get category from first column
                    category = None
                    for key in row.keys():
                        if key == '' or key.startswith('Unnamed'):
                            category = row[key].strip() if row[key] else None
                            break
                    if not category:
                        category = row.get('Category', '').strip() or None
                    
                    name = row.get('Name', '').strip()
                    vintage = row.get('Vintage', '').strip() or None
                    size = row.get('Size', '').strip() or None
                    price = row.get('In ex mva', '').strip() or None
                    selling_price = row.get('Selling Price', '').strip() or None
                    
                    amount_str = row.get('Amount', '').strip()
                    amount = int(amount_str) if amount_str and amount_str.isdigit() else 0
                    
                    if not name:
                        continue
                    
                    existing = cursor.execute(
                        'SELECT id FROM wines WHERE name = ? AND vintage = ? AND size = ?',
                        (name, vintage, size)
                    ).fetchone()
                    
                    if existing:
                        cursor.execute(
                            '''UPDATE wines SET initial_stock = COALESCE(initial_stock, ?), 
                                current_stock = ?, category = ?, price = ?, selling_price = ? 
                                WHERE id = ?''',
                            (amount, amount, category, price, selling_price, existing['id'])
                        )
                        updated += 1
                    else:
                        cursor.execute(
                            '''INSERT INTO wines (category, name, vintage, size, price, selling_price, initial_stock, current_stock)
                               VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
                            (category, name, vintage, size, price, selling_price, amount, amount)
                        )
                        imported += 1
                except Exception as e:
                    print(f"Error processing {row.get('Name', 'Unknown')}: {str(e)}")
            
            conn.commit()
            conn.close()
            
            # Create initial snapshot
            create_daily_snapshot()
            
            print(f"Auto-imported CSV: {imported} new, {updated} updated")
            return True
    except Exception as e:
        print(f"Error auto-importing CSV: {str(e)}")
        return False

def export_to_csv():
    """Export current inventory to CSV file, updating the Amount column"""
    if not os.path.exists(CSV_FILE_PATH):
        print(f"CSV file not found: {CSV_FILE_PATH}")
        return False
    
    try:
        import json
        
        # Read existing CSV to preserve structure and other columns
        with open(CSV_FILE_PATH, 'r', encoding='utf-8') as file:
            reader = csv.DictReader(file)
            rows = list(reader)
            fieldnames = reader.fieldnames
        
        # Get current stock for all wines
        conn = get_db_connection()
        wines_dict = {}
        wines_data = conn.execute('SELECT name, vintage, size, current_stock FROM wines').fetchall()
        for wine in wines_data:
            wine_dict = dict(wine)
            key = (wine_dict['name'], wine_dict.get('vintage'), wine_dict.get('size'))
            wines_dict[key] = wine_dict['current_stock']
        conn.close()
        
        # Update Amount column in rows
        for row in rows:
            name = row.get('Name', '').strip()
            vintage = row.get('Vintage', '').strip() or None
            size = row.get('Size', '').strip() or None
            key = (name, vintage, size)
            
            if key in wines_dict:
                row['Amount'] = str(wines_dict[key])
            else:
                row['Amount'] = '0'
        
        # Write updated CSV
        with open(CSV_FILE_PATH, 'w', encoding='utf-8', newline='') as file:
            writer = csv.DictWriter(file, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(rows)
        
        print(f"Exported inventory to CSV: {CSV_FILE_PATH}")
        return True
    except Exception as e:
        print(f"Error exporting to CSV: {str(e)}")
        return False

if __name__ == '__main__':
    # Initialize database on startup
    init_db()
    
    # Auto-import CSV file on startup (if file exists)
    if os.path.exists(CSV_FILE_PATH):
        print("Auto-importing CSV file on startup...")
        auto_import_csv_from_file()
    else:
        print(f"CSV file not found: {CSV_FILE_PATH} (skipping auto-import)")
    
    # Run the app
    # Use PORT from environment variable (for deployment) or default to 5001
    port = int(os.environ.get('PORT', 5001))
    print(f"Starting server on http://0.0.0.0:{port}")
    app.run(debug=False, host='0.0.0.0', port=port)


