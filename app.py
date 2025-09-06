# app.py - Updated with proper error handling and connection checks
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from flask_socketio import SocketIO, emit
import json
import os
from datetime import datetime
from functools import wraps
import uuid
import hashlib
import threading
import time

# app.py
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from flask_socketio import SocketIO, emit
from flask_cors import CORS  # <-- ADD THIS LINE
import json
import os
from datetime import datetime
from functools import wraps
import uuid
import hashlib
import threading
import time

app = Flask(__name__)
app.config['SECRET_KEY'] = 'cinespa_secret_key_2023'
socketio = SocketIO(app)

# Add health check endpoint
@app.route('/api/health')
def health_check():
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'version': '1.0.0'
    })

# Ensure data directory exists
os.makedirs('data', exist_ok=True)

# Simple in-memory cache for frequently accessed data
class DataCache:
    def __init__(self):
        self._tasks = None
        self._users = None
        self._projects = None
        self._cache_time = {}
        self._cache_timeout = 30  # seconds

    def _is_cache_valid(self, key):
        if key not in self._cache_time:
            return False
        return (time.time() - self._cache_time[key]) < self._cache_timeout

    def get_tasks(self):
        if not self._is_cache_valid('tasks') or self._tasks is None:
            self._tasks = self._load_tasks()
            self._cache_time['tasks'] = time.time()
        return self._tasks

    def get_users(self):
        if not self._is_cache_valid('users') or self._users is None:
            self._users = self._load_users()
            self._cache_time['users'] = time.time()
        return self._users

    def get_projects(self):
        if not self._is_cache_valid('projects') or self._projects is None:
            self._projects = self._load_projects()
            self._cache_time['projects'] = time.time()
        return self._projects

    def invalidate_cache(self, key=None):
        if key:
            if key in self._cache_time:
                del self._cache_time[key]
            if key == 'tasks':
                self._tasks = None
            elif key == 'users':
                self._users = None
            elif key == 'projects':
                self._projects = None
        else:
            self._cache_time = {}
            self._tasks = None
            self._users = None
            self._projects = None

    def _load_tasks(self):
        if not os.path.exists('data/tasks.json'):
            return []
        
        try:
            with open('data/tasks.json', 'r') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading tasks: {e}")
            return []

    def _load_users(self):
        if not os.path.exists('data/users.json'):
            return []
        
        try:
            with open('data/users.json', 'r') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading users: {e}")
            return []

    def _load_projects(self):
        if not os.path.exists('data/projects.json'):
            return []
        
        try:
            with open('data/projects.json', 'r') as f:
                return json.load(f)
        except Exception as e:
            print(f"Error loading projects: {e}")
            return []

# Initialize cache
data_cache = DataCache()

# Initialize data files if they don't exist
def init_data():
    if not os.path.exists('data/tasks.json'):
        with open('data/tasks.json', 'w') as f:
            json.dump([], f)
    
    if not os.path.exists('data/users.json'):
        with open('data/users.json', 'w') as f:
            json.dump([
                {"id": "1", "name": "Admin User", "email": "cinespa@marktechnologies.in", "password": hash_password("admin123"), "role": "admin"}
            ], f)
    
    if not os.path.exists('data/projects.json'):
        with open('data/projects.json', 'w') as f:
            json.dump([
                {"id": "1", "name": "Summer Blockbuster", "status": "In Production", "start_date": "2023-06-01", "end_date": "2023-12-15"},
                {"id": "2", "name": "Indie Drama", "status": "Pre-Production", "start_date": "2023-09-01", "end_date": "2024-02-28"}
            ], f)

# Hash password function
def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

# Save data functions
def save_tasks(tasks):
    try:
        with open('data/tasks.json', 'w') as f:
            json.dump(tasks, f, indent=2)
        data_cache.invalidate_cache('tasks')
    except Exception as e:
        print(f"Error saving tasks: {e}")

def save_users(users):
    try:
        with open('data/users.json', 'w') as f:
            json.dump(users, f, indent=2)
        data_cache.invalidate_cache('users')
    except Exception as e:
        print(f"Error saving users: {e}")

# Load data functions (optimized with caching)
def load_tasks():
    return data_cache.get_tasks()

def load_users():
    return data_cache.get_users()

def load_projects():
    return data_cache.get_projects()

# Login required decorator
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

# Routes
@app.route('/')
@login_required
def index():
    return render_template('index.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        
        users = load_users()
        hashed_password = hash_password(password)
        user = next((u for u in users if u['email'] == email and u['password'] == hashed_password), None)
        
        if user:
            session['user_id'] = user['id']
            session['user_name'] = user['name']
            session['user_role'] = user['role']
            flash('Login successful!', 'success')
            return redirect(url_for('index'))
        else:
            flash('Invalid credentials. Please try again.', 'error')
    
    return render_template('login.html')

@app.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        confirm_password = request.form['confirm_password']
        
        # Validation
        if not name or not email or not password:
            flash('All fields are required.', 'error')
            return render_template('signup.html')
        
        if password != confirm_password:
            flash('Passwords do not match.', 'error')
            return render_template('signup.html')
        
        users = load_users()
        
        # Check if user already exists
        if any(u['email'] == email for u in users):
            flash('Email already registered. Please login.', 'error')
            return render_template('signup.html')
        
        # Create new user
        new_user = {
            'id': str(uuid.uuid4()),
            'name': name,
            'email': email,
            'password': hash_password(password),
            'role': 'user'  # Default role
        }
        
        users.append(new_user)
        save_users(users)
        
        flash('Account created successfully! Please login.', 'success')
        return redirect(url_for('login'))
    
    return render_template('signup.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

@app.route('/tasks')
@login_required
def tasks():
    tasks = load_tasks()
    users = load_users()
    projects = load_projects()
    return render_template('tasks.html', tasks=tasks, users=users, projects=projects)

@app.route('/team')
@login_required
def team():
    users = load_users()
    return render_template('team.html', users=users)

@app.route('/calendar')
@login_required
def calendar():
    tasks = load_tasks()
    return render_template('calendar.html', tasks=tasks)

@app.route('/reports')
@login_required
def reports():
    tasks = load_tasks()
    users = load_users()
    projects = load_projects()
    
    # Calculate statistics
    total_tasks = len(tasks)
    completed_tasks = len([t for t in tasks if t['status'] == 'Completed'])
    in_progress_tasks = len([t for t in tasks if t['status'] == 'In Progress'])
    
    return render_template('reports.html', 
                          total_tasks=total_tasks,
                          completed_tasks=completed_tasks,
                          in_progress_tasks=in_progress_tasks,
                          users=users,
                          projects=projects)

# API Routes
@app.route('/api/tasks', methods=['GET'])
@login_required
def get_tasks():
    tasks = load_tasks()
    return jsonify(tasks)

@app.route('/api/tasks', methods=['POST'])
@login_required
def create_task():
    data = request.get_json()
    tasks = load_tasks()
    
    new_task = {
        'id': str(uuid.uuid4()),
        'title': data['title'],
        'description': data['description'],
        'assigned_to': data['assigned_to'],
        'project_id': data['project_id'],
        'status': 'To Do',
        'priority': data['priority'],
        'due_date': data['due_date'],
        'created_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'updated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    }
    
    tasks.append(new_task)
    save_tasks(tasks)
    
    # Emit real-time update
    socketio.emit('task_updated', {'action': 'created', 'task': new_task})
    
    return jsonify(new_task), 201

@app.route('/api/tasks/<task_id>', methods=['PUT'])
@login_required
def update_task(task_id):
    data = request.get_json()
    tasks = load_tasks()
    
    task = next((t for t in tasks if t['id'] == task_id), None)
    if not task:
        return jsonify({'error': 'Task not found'}), 404
    
    task.update({
        'title': data.get('title', task['title']),
        'description': data.get('description', task['description']),
        'assigned_to': data.get('assigned_to', task['assigned_to']),
        'project_id': data.get('project_id', task['project_id']),
        'status': data.get('status', task['status']),
        'priority': data.get('priority', task['priority']),
        'due_date': data.get('due_date', task['due_date']),
        'updated_at': datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    })
    
    save_tasks(tasks)
    
    # Emit real-time update
    socketio.emit('task_updated', {'action': 'updated', 'task': task})
    
    return jsonify(task)

@app.route('/api/tasks/<task_id>', methods=['DELETE'])
@login_required
def delete_task(task_id):
    tasks = load_tasks()
    tasks = [t for t in tasks if t['id'] != task_id]
    save_tasks(tasks)
    
    # Emit real-time update
    socketio.emit('task_updated', {'action': 'deleted', 'task_id': task_id})
    
    return '', 204

# SocketIO event handlers
@socketio.on('connect')
def handle_connect():
    print('Client connected')

@socketio.on('disconnect')
def handle_disconnect():
    print('Client disconnected')

if __name__ == '__main__':
    init_data()
    socketio.run(app, debug=True, host='0.0.0.0', port=5000)