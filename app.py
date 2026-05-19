from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from flask_socketio import SocketIO, emit
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
import secrets
import hashlib
import json

app = Flask(__name__)
app.config['SECRET_KEY'] = secrets.token_hex(32)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///voting.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(hours=2)

db = SQLAlchemy(app)
socketio = SocketIO(app, cors_allowed_origins="*")

# Database Models
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    is_admin = db.Column(db.Boolean, default=False)
    voter_id = db.Column(db.String(50), unique=True)
    has_voted = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

class Election(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    start_time = db.Column(db.DateTime, nullable=False)
    end_time = db.Column(db.DateTime, nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    candidates = db.relationship('Candidate', backref='election', lazy=True, cascade='all, delete-orphan')
    votes = db.relationship('Vote', backref='election', lazy=True, cascade='all, delete-orphan')

class Candidate(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    party = db.Column(db.String(100))
    description = db.Column(db.Text)
    election_id = db.Column(db.Integer, db.ForeignKey('election.id'), nullable=False)
    votes_count = db.Column(db.Integer, default=0)
    
class Vote(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    voter_hash = db.Column(db.String(64), nullable=False)  # Anonymized voter ID
    candidate_id = db.Column(db.Integer, db.ForeignKey('candidate.id'), nullable=False)
    election_id = db.Column(db.Integer, db.ForeignKey('election.id'), nullable=False)
    vote_hash = db.Column(db.String(64), unique=True)  # Blockchain-style verification
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    ip_address = db.Column(db.String(50))

# Routes
@app.route('/')
def index():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        data = request.get_json()
        
        # Check if user exists
        if User.query.filter_by(username=data['username']).first():
            return jsonify({'success': False, 'message': 'Username already exists'}), 400
        
        if User.query.filter_by(email=data['email']).first():
            return jsonify({'success': False, 'message': 'Email already registered'}), 400
        
        # Create new user
        user = User(
            username=data['username'],
            email=data['email'],
            voter_id=secrets.token_hex(8)
        )
        user.set_password(data['password'])
        
        db.session.add(user)
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Registration successful!', 'voter_id': user.voter_id})
    
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        data = request.get_json()
        user = User.query.filter_by(username=data['username']).first()
        
        if user and user.check_password(data['password']):
            session['user_id'] = user.id
            session['username'] = user.username
            session['is_admin'] = user.is_admin
            session.permanent = True
            return jsonify({'success': True, 'is_admin': user.is_admin})
        
        return jsonify({'success': False, 'message': 'Invalid credentials'}), 401
    
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('login'))
    
    user = User.query.get(session['user_id'])
    elections = Election.query.filter(
        Election.is_active == True,
        Election.start_time <= datetime.utcnow(),
        Election.end_time >= datetime.utcnow()
    ).all()
    
    return render_template('dashboard.html', user=user, elections=elections)

@app.route('/admin')
def admin():
    if 'user_id' not in session or not session.get('is_admin'):
        return redirect(url_for('dashboard'))
    
    elections = Election.query.all()
    return render_template('admin.html', elections=elections)

@app.route('/api/create_election', methods=['POST'])
def create_election():
    if 'user_id' not in session or not session.get('is_admin'):
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403
    
    data = request.get_json()
    
    election = Election(
        title=data['title'],
        description=data['description'],
        start_time=datetime.fromisoformat(data['start_time']),
        end_time=datetime.fromisoformat(data['end_time']),
        created_by=session['user_id']
    )
    
    db.session.add(election)
    db.session.commit()
    
    # Add candidates
    for candidate_data in data['candidates']:
        candidate = Candidate(
            name=candidate_data['name'],
            party=candidate_data.get('party', ''),
            description=candidate_data.get('description', ''),
            election_id=election.id
        )
        db.session.add(candidate)
    
    db.session.commit()
    
    return jsonify({'success': True, 'election_id': election.id})

@app.route('/api/elections/<int:election_id>')
def get_election(election_id):
    election = Election.query.get_or_404(election_id)
    candidates = Candidate.query.filter_by(election_id=election_id).all()
    
    return jsonify({
        'id': election.id,
        'title': election.title,
        'description': election.description,
        'start_time': election.start_time.isoformat(),
        'end_time': election.end_time.isoformat(),
        'candidates': [{
            'id': c.id,
            'name': c.name,
            'party': c.party,
            'description': c.description,
            'votes_count': c.votes_count
        } for c in candidates]
    })

@app.route('/api/vote', methods=['POST'])
def vote():
    if 'user_id' not in session:
        return jsonify({'success': False, 'message': 'Please login to vote'}), 401
    
    data = request.get_json()
    user = User.query.get(session['user_id'])
    election = Election.query.get(data['election_id'])
    
    # Check if election is active
    now = datetime.utcnow()
    if now < election.start_time or now > election.end_time:
        return jsonify({'success': False, 'message': 'Election is not active'}), 400
    
    # Check if user already voted in this election
    voter_hash = hashlib.sha256(f"{user.id}:{election.id}".encode()).hexdigest()
    if Vote.query.filter_by(voter_hash=voter_hash, election_id=election.id).first():
        return jsonify({'success': False, 'message': 'You have already voted in this election'}), 400
    
    # Create vote with blockchain-style hash
    vote_data = f"{voter_hash}:{data['candidate_id']}:{datetime.utcnow().isoformat()}"
    vote_hash = hashlib.sha256(vote_data.encode()).hexdigest()
    
    vote = Vote(
        voter_hash=voter_hash,
        candidate_id=data['candidate_id'],
        election_id=election.id,
        vote_hash=vote_hash,
        ip_address=request.remote_addr
    )
    
    # Update candidate vote count
    candidate = Candidate.query.get(data['candidate_id'])
    candidate.votes_count += 1
    
    db.session.add(vote)
    db.session.commit()
    
    # Emit real-time update
    socketio.emit('vote_update', {
        'election_id': election.id,
        'candidate_id': candidate.id,
        'votes_count': candidate.votes_count
    }, broadcast=True)
    
    return jsonify({
        'success': True, 
        'message': 'Vote recorded successfully!',
        'vote_hash': vote_hash
    })

@app.route('/api/results/<int:election_id>')
def get_results(election_id):
    candidates = Candidate.query.filter_by(election_id=election_id).order_by(Candidate.votes_count.desc()).all()
    total_votes = sum(c.votes_count for c in candidates)
    
    results = [{
        'name': c.name,
        'party': c.party,
        'votes': c.votes_count,
        'percentage': round((c.votes_count / total_votes * 100) if total_votes > 0 else 0, 2)
    } for c in candidates]
    
    return jsonify(results)

@app.route('/results/<int:election_id>')
def results_page(election_id):
    election = Election.query.get_or_404(election_id)
    return render_template('results.html', election=election)

# SocketIO event handlers
@socketio.on('connect')
def handle_connect():
    print('Client connected')

@socketio.on('disconnect')
def handle_disconnect():
    print('Client disconnected')

# Initialize database and create admin user
def init_db():
    with app.app_context():
        db.create_all()
        
        # Create admin user if not exists
        if not User.query.filter_by(username='admin').first():
            admin = User(
                username='admin',
                email='admin@voting.com',
                is_admin=True,
                voter_id='ADMIN001'
            )
            admin.set_password('admin123')
            db.session.add(admin)
            db.session.commit()
            print('Admin user created: username=admin, password=admin123')

if __name__ == '__main__':
    init_db()
    socketio.run(app, debug=True, host='0.0.0.0', port=5000)
