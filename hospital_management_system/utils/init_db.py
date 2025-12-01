"""
Database initialization utilities
"""
from models import db, User, Department
from config import Config

def init_admin():
    """Initialize admin user if it doesn't exist"""
    admin = User.query.filter_by(username=Config.ADMIN_USERNAME, role='admin').first()
    if not admin:
        admin = User(
            username=Config.ADMIN_USERNAME,
            email=Config.ADMIN_EMAIL,
            role='admin'
        )
        admin.set_password(Config.ADMIN_PASSWORD)
        db.session.add(admin)
        db.session.commit()
        print(f"Admin user created: {Config.ADMIN_USERNAME}")


def init_departments():
    """Initialize default departments if they don't exist"""
    default_departments = [
        {
            'name': 'Cardiology',
            'description': 'Cardiology is a branch of medicine that deals with disorders of the heart and the cardiovascular system.'
        },
        {
            'name': 'Oncology',
            'description': 'Oncology is a branch of medicine that deals with the prevention, diagnosis, and treatment of cancer.'
        },
        {
            'name': 'General',
            'description': 'General medicine provides comprehensive primary healthcare services for patients of all ages.'
        },
        {
            'name': 'Neurology',
            'description': 'Neurology is a branch of medicine dealing with disorders of the nervous system.'
        },
        {
            'name': 'Orthopedics',
            'description': 'Orthopedics is the medical specialty that focuses on injuries and diseases of the musculoskeletal system.'
        }
    ]
    
    for dept_data in default_departments:
        dept = Department.query.filter_by(name=dept_data['name']).first()
        if not dept:
            dept = Department(**dept_data)
            db.session.add(dept)
    
    db.session.commit()
    print("Default departments initialized")




