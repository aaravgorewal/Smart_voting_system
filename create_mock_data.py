from app import app, db, User, Election, Candidate, Vote
from datetime import datetime, timedelta
import hashlib

def create_mock_data():
    with app.app_context():
        print("Creating mock data...")
        
        # Create sample voters
        voters = []
        voter_names = ['Rahul', 'Priya', 'Amit', 'Sneha', 'Vikram', 'Anjali', 'Rohan', 'Kavya']
        
        for i, name in enumerate(voter_names, 1):
            if not User.query.filter_by(username=name.lower()).first():
                user = User(
                    username=name.lower(),
                    email=f'{name.lower()}@gmail.com',
                    voter_id=f'VOTER{i:03d}'
                )
                user.set_password('password123')
                db.session.add(user)
                voters.append(user)
        
        db.session.commit()
        print(f"✓ Created {len(voters)} voters")
        
        # Create Election 1: Presidential Election
        if not Election.query.filter_by(title='Presidential Election 2025').first():
            election1 = Election(
                title='Presidential Election 2025',
                description='चुनें अपना अगला राष्ट्रपति - एक नया भारत की शुरुआत',
                start_time=datetime.utcnow() - timedelta(hours=1),
                end_time=datetime.utcnow() + timedelta(days=7),
                created_by=1,
                is_active=True
            )
            db.session.add(election1)
            db.session.commit()
            
            # Add candidates
            candidates1 = [
                {'name': 'नरेंद्र मोदी', 'party': 'भारतीय जनता पार्टी (BJP)', 'description': 'Development और Digital India के vision के साथ'},
                {'name': 'राहुल गांधी', 'party': 'भारतीय राष्ट्रीय कांग्रेस (INC)', 'description': 'Youth empowerment और social justice पर focus'},
                {'name': 'अरविंद केजरीवाल', 'party': 'आम आदमी पार्टी (AAP)', 'description': 'Education और healthcare reforms के champion'}
            ]
            
            for cand in candidates1:
                candidate = Candidate(
                    name=cand['name'],
                    party=cand['party'],
                    description=cand['description'],
                    election_id=election1.id,
                    votes_count=0
                )
                db.session.add(candidate)
            
            db.session.commit()
            print(f"✓ Created Election: {election1.title} with 3 candidates")
        
        # Create Election 2: State Assembly Election
        if not Election.query.filter_by(title='Delhi Assembly Election 2025').first():
            election2 = Election(
                title='Delhi Assembly Election 2025',
                description='दिल्ली की जनता चुनेगी अपनी सरकार',
                start_time=datetime.utcnow() - timedelta(hours=2),
                end_time=datetime.utcnow() + timedelta(days=5),
                created_by=1,
                is_active=True
            )
            db.session.add(election2)
            db.session.commit()
            
            # Add candidates
            candidates2 = [
                {'name': 'अतिशी मार्लेना', 'party': 'AAP', 'description': 'शिक्षा मंत्री - Education revolution की architect'},
                {'name': 'मनीष सिसोदिया', 'party': 'AAP', 'description': 'Infrastructure development expert'},
                {'name': 'विजेंदर गुप्ता', 'party': 'BJP', 'description': 'Senior leader with administrative experience'},
                {'name': 'सुभाष चोपड़ा', 'party': 'INC', 'description': 'Veteran politician और people\'s representative'}
            ]
            
            for cand in candidates2:
                candidate = Candidate(
                    name=cand['name'],
                    party=cand['party'],
                    description=cand['description'],
                    election_id=election2.id,
                    votes_count=0
                )
                db.session.add(candidate)
            
            db.session.commit()
            print(f"✓ Created Election: {election2.title} with 4 candidates")
        
        # Add some sample votes
        print("\nAdding sample votes...")
        
        # Get elections and candidates
        election1 = Election.query.filter_by(title='Presidential Election 2025').first()
        election2 = Election.query.filter_by(title='Delhi Assembly Election 2025').first()
        
        if election1:
            candidates1 = Candidate.query.filter_by(election_id=election1.id).all()
            # Add votes from first 4 voters
            vote_distribution = [0, 1, 1, 0, 2, 0, 1, 2]  # Which candidate index each voter votes for
            
            all_users = User.query.filter(User.is_admin == False).all()
            for i, user in enumerate(all_users[:5]):
                candidate_index = vote_distribution[i] % len(candidates1)
                candidate = candidates1[candidate_index]
                
                voter_hash = hashlib.sha256(f"{user.id}:{election1.id}".encode()).hexdigest()
                
                # Check if already voted
                if not Vote.query.filter_by(voter_hash=voter_hash, election_id=election1.id).first():
                    vote_data = f"{voter_hash}:{candidate.id}:{datetime.utcnow().isoformat()}"
                    vote_hash = hashlib.sha256(vote_data.encode()).hexdigest()
                    
                    vote = Vote(
                        voter_hash=voter_hash,
                        candidate_id=candidate.id,
                        election_id=election1.id,
                        vote_hash=vote_hash,
                        ip_address='127.0.0.1'
                    )
                    candidate.votes_count += 1
                    db.session.add(vote)
        
        if election2:
            candidates2 = Candidate.query.filter_by(election_id=election2.id).all()
            # Add votes from next 3 voters
            vote_distribution2 = [0, 1, 2, 3, 0, 1]
            
            all_users = User.query.filter(User.is_admin == False).all()
            for i, user in enumerate(all_users[5:8]):
                candidate_index = vote_distribution2[i] % len(candidates2)
                candidate = candidates2[candidate_index]
                
                voter_hash = hashlib.sha256(f"{user.id}:{election2.id}".encode()).hexdigest()
                
                if not Vote.query.filter_by(voter_hash=voter_hash, election_id=election2.id).first():
                    vote_data = f"{voter_hash}:{candidate.id}:{datetime.utcnow().isoformat()}"
                    vote_hash = hashlib.sha256(vote_data.encode()).hexdigest()
                    
                    vote = Vote(
                        voter_hash=voter_hash,
                        candidate_id=candidate.id,
                        election_id=election2.id,
                        vote_hash=vote_hash,
                        ip_address='127.0.0.1'
                    )
                    candidate.votes_count += 1
                    db.session.add(vote)
        
        db.session.commit()
        print("✓ Added sample votes")
        
        print("\n" + "="*60)
        print("🎉 MOCK DATA CREATED SUCCESSFULLY!")
        print("="*60)
        print("\n📋 Sample Voter Accounts:")
        print("-" * 60)
        for name in voter_names[:5]:
            print(f"  Username: {name.lower():<15} Password: password123")
        
        print("\n👨‍💼 Admin Account:")
        print("-" * 60)
        print(f"  Username: admin           Password: admin123")
        
        print("\n🗳️  Active Elections:")
        print("-" * 60)
        all_elections = Election.query.filter_by(is_active=True).all()
        for e in all_elections:
            candidates = Candidate.query.filter_by(election_id=e.id).all()
            total_votes = sum(c.votes_count for c in candidates)
            print(f"  • {e.title}")
            print(f"    Candidates: {len(candidates)} | Total Votes: {total_votes}")
        
        print("\n🌐 Open in browser: http://127.0.0.1:5000")
        print("="*60 + "\n")

if __name__ == '__main__':
    create_mock_data()
