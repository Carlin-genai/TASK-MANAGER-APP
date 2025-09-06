# backend/app.py
from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from datetime import datetime, timedelta # For handling dates and calculating reminders

app = Flask(__name__)
# Configure the SQLite database. Consider using PostgreSQL/MySQL for production.
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///taskmanager.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Enable CORS for all routes to allow frontend interaction
# Explicitly allow the Lovable preview origin
CORS(app, origins=["https://preview--cinespa-suite.lovable.app", "http://localhost:5000", "http://127.0.0.1:5000"])

db = SQLAlchemy(app)

# --- Database Models ---

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False) # Remember to hash passwords!
    tasks = db.relationship('Task', backref='owner', lazy=True, foreign_keys='Task.user_id')
    team_tasks = db.relationship('Task', backref='assigned_user', lazy=True, foreign_keys='Task.assigned_to_id')
    journals = db.relationship('JournalEntry', backref='user', lazy=True)

class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    status = db.Column(db.String(50), default='To Do') # e.g., 'To Do', 'In Progress', 'Done', 'Overdue'
    due_date = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    reminder_time = db.Column(db.DateTime) # When the user wants to be reminded
    # Note: Storing notes directly in the task. Alternatively, you could have a separate Note model.
    note = db.Column(db.Text)

    # Foreign Keys for relationships
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False) # Owner/Creator
    assigned_to_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True) # Assigned User (for team tasks)
    project_id = db.Column(db.Integer, db.ForeignKey('project.id'), nullable=True) # Optional project association

class Project(db.Model): # Optional: Group tasks under projects
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    tasks = db.relationship('Task', backref='project', lazy=True)

class JournalEntry(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text)
    date = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(50), default='Draft') # e.g., 'Draft', 'Completed'
    due_date = db.Column(db.DateTime)
    reminder_time = db.Column(db.DateTime)
    note = db.Column(db.Text)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

# --- Helper Functions ---
def task_to_dict(task):
    """Convert a Task object to a dictionary for JSON serialization."""
    return {
        'id': task.id,
        'title': task.title,
        'description': task.description,
        'status': task.status,
        'due_date': task.due_date.isoformat() if task.due_date else None,
        'created_at': task.created_at.isoformat(),
        'updated_at': task.updated_at.isoformat(),
        'reminder_time': task.reminder_time.isoformat() if task.reminder_time else None,
        'note': task.note,
        'user_id': task.user_id,
        'assigned_to_id': task.assigned_to_id,
        'assigned_to_username': task.assigned_user.username if task.assigned_user else None, # Add username if needed
        'project_id': task.project_id,
        'project_name': task.project.name if task.project else None # Add project name if needed
    }

def journal_to_dict(journal):
    """Convert a JournalEntry object to a dictionary for JSON serialization."""
    return {
        'id': journal.id,
        'title': journal.title,
        'content': journal.content,
        'date': journal.date.isoformat(),
        'status': journal.status,
        'due_date': journal.due_date.isoformat() if journal.due_date else None,
        'reminder_time': journal.reminder_time.isoformat() if journal.reminder_time else None,
        'note': journal.note,
        'user_id': journal.user_id
    }

# --- Routes ---

# --- User Management (Basic - Improve Security!) ---
@app.route('/api/register', methods=['POST'])
def register():
    data = request.get_json()
    username = data.get('username')
    email = data.get('email')
    password = data.get('password') # Remember to hash this!

    if not username or not email or not password:
        return jsonify({'message': 'Missing username, email, or password'}), 400

    # Check if user exists
    if User.query.filter_by(username=username).first() or User.query.filter_by(email=email).first():
        return jsonify({'message': 'Username or email already exists'}), 400

    # Create new user (Remember to hash the password!)
    new_user = User(username=username, email=email, password_hash=password)
    db.session.add(new_user)
    db.session.commit()
    return jsonify({'message': 'User created successfully', 'user_id': new_user.id}), 201

@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')

    user = User.query.filter_by(username=username).first()

    # Check credentials (Remember to compare hashed passwords!)
    if user and user.password_hash == password: # This is NOT secure, just for demo
        # In a real app, return a secure token (e.g., JWT) upon successful login
        return jsonify({'message': 'Login successful', 'user_id': user.id, 'username': user.username}), 200
    else:
        return jsonify({'message': 'Invalid username or password'}), 401


# --- Dashboard ---
@app.route('/api/dashboard/<int:user_id>', methods=['GET'])
def get_dashboard_data(user_id):
    user = User.query.get(user_id)
    if not user:
        return jsonify({'message': 'User not found'}), 404

    # Get user's own tasks (owned or assigned)
    owned_tasks_count = Task.query.filter(
        (Task.user_id == user_id) | (Task.assigned_to_id == user_id)
    ).count()
    assigned_tasks_count = Task.query.filter_by(assigned_to_id=user_id).count()
    total_tasks_count = owned_tasks_count + assigned_tasks_count

    # Example: Get tasks due soon (e.g., within 3 days)
    soon_due_tasks = Task.query.filter(
        (Task.user_id == user_id) | (Task.assigned_to_id == user_id),
        Task.due_date <= datetime.utcnow() + timedelta(days=3),
        Task.due_date >= datetime.utcnow(),
        Task.status != 'Done'
    ).all()

    # Example: Get overdue tasks
    overdue_tasks = Task.query.filter(
        (Task.user_id == user_id) | (Task.assigned_to_id == user_id),
        Task.due_date < datetime.utcnow(),
        Task.status != 'Done'
    ).all()

    return jsonify({
        'user_id': user_id,
        'username': user.username,
        'dashboard_title': 'CINESPA - LUXURY HOME THEATRES AND AUTOMATIONS',
        'owned_tasks_count': owned_tasks_count,
        'assigned_tasks_count': assigned_tasks_count,
        'total_tasks_count': total_tasks_count,
        'soon_due_tasks': [task_to_dict(task) for task in soon_due_tasks],
        'overdue_tasks': [task_to_dict(task) for task in overdue_tasks]
    }), 200


# --- My Tasks (User's Owned Tasks) ---
@app.route('/api/tasks/my/<int:user_id>', methods=['GET'])
def get_my_tasks(user_id):
    tasks = Task.query.filter_by(user_id=user_id).all()
    return jsonify([task_to_dict(task) for task in tasks]), 200

# --- Updated Task Endpoint to handle both GET and POST ---
@app.route('/api/tasks', methods=['GET', 'POST'])
def handle_tasks():
    if request.method == 'GET':
        # Handle GET request - return all tasks (you might want to filter by user)
        # For now, returning all tasks (adjust as needed)
        tasks = Task.query.all()
        return jsonify([task_to_dict(task) for task in tasks]), 200

    elif request.method == 'POST':
        # Handle POST request - create a new task
        data = request.get_json()
        title = data.get('title')
        description = data.get('description')
        status = data.get('status', 'To Do')
        due_date_str = data.get('due_date')
        user_id = data.get('user_id')
        reminder_time_str = data.get('reminder_time')
        note = data.get('note')

        if not title or not user_id:
            return jsonify({'message': 'Title and user_id are required'}), 400

        try:
            due_date = datetime.fromisoformat(due_date_str) if due_date_str else None
            reminder_time = datetime.fromisoformat(reminder_time_str) if reminder_time_str else None
        except ValueError:
            return jsonify({'message': 'Invalid date format. Use ISO format (YYYY-MM-DDTHH:MM:SS)'}), 400

        new_task = Task(
            title=title,
            description=description,
            status=status,
            due_date=due_date,
            user_id=user_id,
            reminder_time=reminder_time,
            note=note
        )
        db.session.add(new_task)
        db.session.commit()
        return jsonify(task_to_dict(new_task)), 201

@app.route('/api/tasks/<int:task_id>', methods=['PUT'])
def update_task(task_id):
    task = Task.query.get(task_id)
    if not task:
        return jsonify({'message': 'Task not found'}), 404

    data = request.get_json()
    task.title = data.get('title', task.title)
    task.description = data.get('description', task.description)
    task.status = data.get('status', task.status)
    due_date_str = data.get('due_date')
    reminder_time_str = data.get('reminder_time')
    task.note = data.get('note', task.note)

    try:
        task.due_date = datetime.fromisoformat(due_date_str) if due_date_str else task.due_date
        task.reminder_time = datetime.fromisoformat(reminder_time_str) if reminder_time_str else task.reminder_time
    except ValueError:
        return jsonify({'message': 'Invalid date format. Use ISO format (YYYY-MM-DDTHH:MM:SS)'}), 400

    task.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify(task_to_dict(task)), 200

@app.route('/api/tasks/<int:task_id>/reset', methods=['POST']) # Reset task status
def reset_task(task_id):
    task = Task.query.get(task_id)
    if not task:
        return jsonify({'message': 'Task not found'}), 404
    task.status = 'To Do'
    task.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify({'message': 'Task reset to "To Do"', 'task': task_to_dict(task)}), 200

@app.route('/api/tasks/<int:task_id>/restart', methods=['POST']) # Restart task (e.g., move to In Progress)
def restart_task(task_id):
    task = Task.query.get(task_id)
    if not task:
        return jsonify({'message': 'Task not found'}), 404
    task.status = 'In Progress' # Or define your own "restart" logic
    task.updated_at = datetime.utcnow()
    db.session.commit()
    return jsonify({'message': 'Task restarted', 'task': task_to_dict(task)}), 200

@app.route('/api/tasks/<int:task_id>', methods=['DELETE'])
def delete_task(task_id):
    task = Task.query.get(task_id)
    if not task:
        return jsonify({'message': 'Task not found'}), 404
    db.session.delete(task)
    db.session.commit()
    return jsonify({'message': 'Task deleted'}), 200


# --- Team Tasks (Tasks assigned to the user) ---
@app.route('/api/tasks/team/<int:user_id>', methods=['GET'])
def get_team_tasks(user_id):
    tasks = Task.query.filter_by(assigned_to_id=user_id).all()
    return jsonify([task_to_dict(task) for task in tasks]), 200


# --- Daily Journal ---
@app.route('/api/journal/<int:user_id>', methods=['GET'])
def get_journal_entries(user_id):
    entries = JournalEntry.query.filter_by(user_id=user_id).all()
    return jsonify([journal_to_dict(entry) for entry in entries]), 200

@app.route('/api/journal', methods=['POST'])
def create_journal_entry():
    data = request.get_json()
    title = data.get('title')
    content = data.get('content')
    user_id = data.get('user_id')
    status = data.get('status', 'Draft')
    due_date_str = data.get('due_date')
    reminder_time_str = data.get('reminder_time')
    note = data.get('note')

    if not title or not user_id:
        return jsonify({'message': 'Title and user_id are required'}), 400

    try:
        date = datetime.fromisoformat(due_date_str) if due_date_str else datetime.utcnow()
        due_date = datetime.fromisoformat(due_date_str) if due_date_str else None
        reminder_time = datetime.fromisoformat(reminder_time_str) if reminder_time_str else None
    except ValueError:
        return jsonify({'message': 'Invalid date format. Use ISO format (YYYY-MM-DDTHH:MM:SS)'}), 400

    new_entry = JournalEntry(
        title=title,
        content=content,
        date=date,
        status=status,
        due_date=due_date,
        reminder_time=reminder_time,
        note=note,
        user_id=user_id
    )
    db.session.add(new_entry)
    db.session.commit()
    return jsonify(journal_to_dict(new_entry)), 201

@app.route('/api/journal/<int:entry_id>', methods=['PUT'])
def update_journal_entry(entry_id):
    entry = JournalEntry.query.get(entry_id)
    if not entry:
        return jsonify({'message': 'Journal entry not found'}), 404

    data = request.get_json()
    entry.title = data.get('title', entry.title)
    entry.content = data.get('content', entry.content)
    entry.status = data.get('status', entry.status)
    due_date_str = data.get('due_date')
    reminder_time_str = data.get('reminder_time')
    entry.note = data.get('note', entry.note)

    try:
        entry.due_date = datetime.fromisoformat(due_date_str) if due_date_str else entry.due_date
        entry.reminder_time = datetime.fromisoformat(reminder_time_str) if reminder_time_str else entry.reminder_time
    except ValueError:
        return jsonify({'message': 'Invalid date format. Use ISO format (YYYY-MM-DDTHH:MM:SS)'}), 400

    db.session.commit()
    return jsonify(journal_to_dict(entry)), 200

@app.route('/api/journal/<int:entry_id>/reset', methods=['POST'])
def reset_journal_entry(entry_id):
    entry = JournalEntry.query.get(entry_id)
    if not entry:
        return jsonify({'message': 'Journal entry not found'}), 404
    entry.status = 'Draft'
    db.session.commit()
    return jsonify({'message': 'Journal entry reset to "Draft"', 'entry': journal_to_dict(entry)}), 200

@app.route('/api/journal/<int:entry_id>/restart', methods=['POST'])
def restart_journal_entry(entry_id):
    entry = JournalEntry.query.get(entry_id)
    if not entry:
        return jsonify({'message': 'Journal entry not found'}), 404
    entry.status = 'In Progress' # Or your preferred "restart" status
    db.session.commit()
    return jsonify({'message': 'Journal entry restarted', 'entry': journal_to_dict(entry)}), 200

@app.route('/api/journal/<int:entry_id>', methods=['DELETE'])
def delete_journal_entry(entry_id):
    entry = JournalEntry.query.get(entry_id)
    if not entry:
        return jsonify({'message': 'Journal entry not found'}), 404
    db.session.delete(entry)
    db.session.commit()
    return jsonify({'message': 'Journal entry deleted'}), 200


# --- Settings ---
# This would typically involve user profile updates, notification preferences, etc.
# For now, a simple endpoint to get user info
@app.route('/api/settings/<int:user_id>', methods=['GET'])
def get_user_settings(user_id):
    user = User.query.get(user_id)
    if not user:
        return jsonify({'message': 'User not found'}), 404
    return jsonify({
        'user_id': user.id,
        'username': user.username,
        'email': user.email
        # Add more settings fields as needed
    }), 200

@app.route('/api/settings/<int:user_id>', methods=['PUT'])
def update_user_settings(user_id):
    user = User.query.get(user_id)
    if not user:
        return jsonify({'message': 'User not found'}), 404

    data = request.get_json()
    user.username = data.get('username', user.username)
    user.email = data.get('email', user.email)
    # Handle password updates securely!
    # new_password = data.get('new_password')
    # if new_password:
    #     user.password_hash = generate_password_hash(new_password) # Use a proper hashing function

    db.session.commit()
    return jsonify({'message': 'Settings updated successfully'}), 200


# --- Notifications ---
# This endpoint fetches tasks/journal entries with upcoming or past due reminders for a user
@app.route('/api/notifications/<int:user_id>', methods=['GET'])
def get_notifications(user_id):
    now = datetime.utcnow()
    # Get tasks with reminders due soon (e.g., within the next hour) or overdue
    task_reminders = Task.query.filter(
        ((Task.user_id == user_id) | (Task.assigned_to_id == user_id)),
        Task.reminder_time <= now + timedelta(hours=1),
        Task.reminder_time >= now - timedelta(days=1), # Include slightly overdue reminders
        Task.status != 'Done'
    ).all()

    # Get journal entries with reminders due soon or overdue
    journal_reminders = JournalEntry.query.filter(
        JournalEntry.user_id == user_id,
        JournalEntry.reminder_time <= now + timedelta(hours=1),
        JournalEntry.reminder_time >= now - timedelta(days=1),
        JournalEntry.status != 'Completed' # Assuming 'Completed' for journals
    ).all()

    notifications = []
    for task in task_reminders:
        notifications.append({
            'type': 'task_reminder',
            'message': f'Reminder: Task "{task.title}" is due soon or overdue.',
            'task_id': task.id,
            'reminder_time': task.reminder_time.isoformat() if task.reminder_time else None,
            'due_date': task.due_date.isoformat() if task.due_date else None
        })

    for entry in journal_reminders:
        notifications.append({
            'type': 'journal_reminder',
            'message': f'Reminder: Journal entry "{entry.title}" is due soon or overdue.',
            'entry_id': entry.id,
            'reminder_time': entry.reminder_time.isoformat() if entry.reminder_time else None,
            'due_date': entry.due_date.isoformat() if entry.due_date else None
        })

    # Sort notifications by reminder time (closest first)
    notifications.sort(key=lambda x: x['reminder_time'] or '9999-12-31T23:59:59')
    return jsonify(notifications), 200


# --- Analytics ---
@app.route('/api/analytics/tasks-overview/<int:user_id>', methods=['GET'])
def get_analytics_tasks_overview(user_id):
    """
    Provides task overview data for analytics.
    Returns counts for different task statuses and overdue tasks for a specific user.
    """
    user = User.query.get(user_id)
    if not user:
        return jsonify({'message': 'User not found'}), 404

    # Count tasks owned by the user or assigned to the user
    total_owned_or_assigned = Task.query.filter(
        (Task.user_id == user_id) | (Task.assigned_to_id == user_id)
    ).count()

    # Count tasks by status for the user
    # Note: db.func imported from flask_sqlalchemy
    status_counts = db.session.query(Task.status, db.func.count(Task.id)).filter(
        (Task.user_id == user_id) | (Task.assigned_to_id == user_id)
    ).group_by(Task.status).all()

    # Count overdue tasks for the user (not done)
    overdue_count = Task.query.filter(
        (Task.user_id == user_id) | (Task.assigned_to_id == user_id),
        Task.due_date < datetime.utcnow(),
        Task.status != 'Done'
    ).count()

    # Count tasks due soon (e.g., within 7 days) for the user (not done)
    due_soon_count = Task.query.filter(
        (Task.user_id == user_id) | (Task.assigned_to_id == user_id),
        Task.due_date <= datetime.utcnow() + timedelta(days=7),
        Task.due_date >= datetime.utcnow(),
        Task.status != 'Done'
    ).count()

    # Format status counts for JSON response
    status_data = {status: count for status, count in status_counts}

    return jsonify({
        'user_id': user_id,
        'total_tasks': total_owned_or_assigned,
        'status_counts': status_data,
        'overdue_count': overdue_count,
        'due_soon_count': due_soon_count
    }), 200


# --- Calendar ---
@app.route('/api/tasks/calendar/<int:user_id>', methods=['GET'])
def get_calendar_tasks(user_id):
    """
    Provides task data formatted for a calendar view.
    Returns tasks with title and due_date for the specified user (owned or assigned).
    """
    user = User.query.get(user_id)
    if not user:
        return jsonify({'message': 'User not found'}), 404

    # Get tasks relevant to the user for the calendar (owned or assigned)
    tasks = Task.query.filter(
        (Task.user_id == user_id) | (Task.assigned_to_id == user_id)
    ).all()

    # Format tasks for calendar component
    # Lovable's calendar often expects an array of objects with 'title' and 'date'/'start' properties.
    # Adjust keys if your Lovable calendar component expects different field names (e.g., 'start' instead of 'due_date').
    calendar_events = []
    for task in tasks:
        if task.due_date: # Only include tasks with a due date
             # Format for Lovable Calendar: Title and Date string
            calendar_events.append({
                'id': task.id, # Useful for linking back to the task
                'title': task.title,
                'date': task.due_date.isoformat(), # ISO format date string
                # If your Lovable calendar expects 'start' and 'end':
                # 'start': task.due_date.isoformat(),
                # 'end': task.due_date.isoformat(), # Or calculate an end time if needed
                'status': task.status # Optional: include status for potential styling
            })

    return jsonify(calendar_events), 200


# --- Initialize Database Tables ---
# This replaces the deprecated @app.before_first_request
with app.app_context():
    db.create_all()

if __name__ == '__main__':
    app.run(debug=True) # Set debug=False in production
