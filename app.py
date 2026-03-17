import os
from flask import Flask, render_template, url_for, flash, redirect, request, jsonify
from flask_bcrypt import Bcrypt
from flask_login import LoginManager, login_user, current_user, logout_user, login_required
from config import Config
from models import db, User, Task

app = Flask(__name__)
app.config.from_object(Config)

# Initialize Extensions
db.init_app(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message_category = 'info'

@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))

# Initialize Database
with app.app_context():
    os.makedirs(os.path.join(app.root_path, 'instance'), exist_ok=True)
    db.create_all()

# ================= AUTH ROUTES ================= #

@app.route("/register", methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        
        if password != confirm_password:
            flash('Passwords must match.', 'error')
            return redirect(url_for('register'))
            
        user = User.query.filter_by(username=username).first()
        if user:
            flash('Username already exists.', 'error')
            return redirect(url_for('register'))
            
        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
        new_user = User(username=username, password=hashed_password)
        db.session.add(new_user)
        db.session.commit()
        
        flash('Your account has been created! You can now log in.', 'success')
        return redirect(url_for('login'))
        
    return render_template('register.html')

@app.route("/login", methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        remember = True if request.form.get('remember') else False
        
        user = User.query.filter_by(username=username).first()
        if user and bcrypt.check_password_hash(user.password, password):
            login_user(user, remember=remember)
            next_page = request.args.get('next')
            return redirect(next_page) if next_page else redirect(url_for('index'))
        else:
            flash('Login Unsuccessful. Please check username and password', 'error')
            
    return render_template('login.html')

@app.route("/logout")
def logout():
    logout_user()
    return redirect(url_for('login'))

# ================= APP ROUTES ================= #

@app.route("/")
@login_required
def index():
    # Pass tasks to template initially for server-side render
    tasks = Task.query.filter_by(author=current_user).order_by(Task.created_at.desc()).all()
    return render_template('index.html', tasks=tasks)

@app.route("/add-task", methods=['POST'])
@login_required
def add_task():
    data = request.get_json()
    title = data.get('title')
    due_date = data.get('due_date')
    priority = data.get('priority', 'Medium')
    
    if not title:
        return jsonify({'error': 'Title is required'}), 400
        
    task = Task(title=title, due_date=due_date, priority=priority, author=current_user)
    db.session.add(task)
    db.session.commit()
    
    return jsonify({
        'id': task.id,
        'title': task.title,
        'completed': task.completed,
        'due_date': task.due_date,
        'priority': task.priority
    }), 201

@app.route("/update-task/<int:task_id>", methods=['PUT'])
@login_required
def update_task(task_id):
    task = db.session.get(Task, task_id)
    if not task:
        return jsonify({'error': 'Task not found'}), 404
    if task.author != current_user:
        return jsonify({'error': 'Unauthorized'}), 403
        
    data = request.get_json()
    if 'title' in data:
        task.title = data['title']
    if 'due_date' in data:
        task.due_date = data['due_date']
    if 'priority' in data:
        task.priority = data['priority']
        
    db.session.commit()
    return jsonify({'message': 'Task updated successfully'}), 200

@app.route("/toggle-task/<int:task_id>", methods=['POST'])
@login_required
def toggle_task(task_id):
    task = db.session.get(Task, task_id)
    if not task:
        return jsonify({'error': 'Task not found'}), 404
    if task.author != current_user:
        return jsonify({'error': 'Unauthorized'}), 403
        
    task.completed = not task.completed
    db.session.commit()
    
    return jsonify({'id': task.id, 'completed': task.completed}), 200

@app.route("/delete-task/<int:task_id>", methods=['DELETE'])
@login_required
def delete_task(task_id):
    task = db.session.get(Task, task_id)
    if not task:
        return jsonify({'error': 'Task not found'}), 404
    if task.author != current_user:
        return jsonify({'error': 'Unauthorized'}), 403
        
    db.session.delete(task)
    db.session.commit()
    
    return jsonify({'message': 'Task deleted successfully'}), 200

if __name__ == '__main__':
    app.run(debug=True)
