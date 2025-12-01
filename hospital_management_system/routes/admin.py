"""
Admin routes
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from models import db, User, Doctor, Patient, Appointment, Department, Treatment
from utils.decorators import admin_required
from datetime import datetime, date, timedelta
from sqlalchemy import or_, func

admin_bp = Blueprint('admin', __name__)


@admin_bp.route('/')
@admin_bp.route('/dashboard')
@login_required
@admin_required
def dashboard():
    """Admin dashboard"""
    # Get statistics
    total_doctors = Doctor.query.filter_by(is_active=True).count()
    total_patients = Patient.query.join(User).filter(User.is_blacklisted == False).count()
    total_appointments = Appointment.query.count()
    upcoming_appointments = Appointment.query.filter(
        Appointment.status == 'Booked',
        Appointment.appointment_date >= date.today()
    ).count()
    
    # Get recent appointments
    recent_appointments = Appointment.query.filter(
        Appointment.appointment_date >= date.today()
    ).order_by(Appointment.appointment_date, Appointment.appointment_time).limit(10).all()
    
    # Get registered doctors
    doctors = Doctor.query.filter_by(is_active=True).all()
    
    # Get registered patients
    patients = Patient.query.join(User).filter(User.is_blacklisted == False).limit(10).all()
    
    return render_template('admin/dashboard.html',
                         total_doctors=total_doctors,
                         total_patients=total_patients,
                         total_appointments=total_appointments,
                         upcoming_appointments=upcoming_appointments,
                         recent_appointments=recent_appointments,
                         doctors=doctors,
                         patients=patients)


@admin_bp.route('/doctors')
@login_required
@admin_required
def doctors():
    """View all doctors"""
    doctors = Doctor.query.filter_by(is_active=True).all()
    return render_template('admin/doctors.html', doctors=doctors)


@admin_bp.route('/doctors/create', methods=['GET', 'POST'])
@login_required
@admin_required
def create_doctor():
    """Create a new doctor"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        email = request.form.get('email')
        fullname = request.form.get('fullname')
        specialization = request.form.get('specialization')
        department_id = request.form.get('department_id')
        experience_years = request.form.get('experience_years', 0)
        qualifications = request.form.get('qualifications')
        bio = request.form.get('bio')
        contact_number = request.form.get('contact_number')
        
        if not all([username, password, email, fullname]):
            flash('Username, password, email, and fullname are required.', 'danger')
            return redirect(url_for('admin.create_doctor'))
        
        # Check if username exists
        if User.query.filter_by(username=username).first():
            flash('Username already exists.', 'danger')
            return redirect(url_for('admin.create_doctor'))
        
        # Check if email exists
        if User.query.filter_by(email=email).first():
            flash('Email already registered.', 'danger')
            return redirect(url_for('admin.create_doctor'))
        
        # Create user
        user = User(username=username, email=email, role='doctor')
        user.set_password(password)
        
        # Create doctor profile
        doctor = Doctor(
            user=user,
            fullname=fullname,
            specialization=specialization,
            department_id=int(department_id) if department_id else None,
            experience_years=int(experience_years) if experience_years else 0,
            qualifications=qualifications,
            bio=bio,
            contact_number=contact_number
        )
        
        try:
            db.session.add(user)
            db.session.add(doctor)
            db.session.commit()
            flash('Doctor created successfully!', 'success')
            return redirect(url_for('admin.doctors'))
        except Exception as e:
            db.session.rollback()
            flash('Failed to create doctor.', 'danger')
            print(f"Error: {e}")
    
    departments = Department.query.all()
    return render_template('admin/create_doctor.html', departments=departments)


@admin_bp.route('/doctors/<int:doctor_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_doctor(doctor_id):
    """Edit doctor details"""
    doctor = Doctor.query.get_or_404(doctor_id)
    
    if request.method == 'POST':
        doctor.fullname = request.form.get('fullname', doctor.fullname)
        doctor.specialization = request.form.get('specialization', doctor.specialization)
        doctor.department_id = int(request.form.get('department_id')) if request.form.get('department_id') else None
        doctor.experience_years = int(request.form.get('experience_years', doctor.experience_years))
        doctor.qualifications = request.form.get('qualifications', doctor.qualifications)
        doctor.bio = request.form.get('bio', doctor.bio)
        doctor.contact_number = request.form.get('contact_number', doctor.contact_number)
        
        # Update user details
        if request.form.get('email'):
            doctor.user.email = request.form.get('email')
        if request.form.get('password'):
            doctor.user.set_password(request.form.get('password'))
        
        try:
            db.session.commit()
            flash('Doctor updated successfully!', 'success')
            return redirect(url_for('admin.doctors'))
        except Exception as e:
            db.session.rollback()
            flash('Failed to update doctor.', 'danger')
            print(f"Error: {e}")
    
    departments = Department.query.all()
    return render_template('admin/edit_doctor.html', doctor=doctor, departments=departments)


@admin_bp.route('/doctors/<int:doctor_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_doctor(doctor_id):
    """Delete doctor"""
    doctor = Doctor.query.get_or_404(doctor_id)
    try:
        # Soft delete - mark as inactive
        doctor.is_active = False
        doctor.user.is_active = False
        db.session.commit()
        flash('Doctor deleted successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Failed to delete doctor.', 'danger')
        print(f"Error: {e}")
    
    return redirect(url_for('admin.doctors'))


@admin_bp.route('/doctors/<int:doctor_id>/blacklist', methods=['POST'])
@login_required
@admin_required
def blacklist_doctor(doctor_id):
    """Blacklist/unblacklist doctor"""
    doctor = Doctor.query.get_or_404(doctor_id)
    doctor.user.is_blacklisted = not doctor.user.is_blacklisted
    try:
        db.session.commit()
        action = 'blacklisted' if doctor.user.is_blacklisted else 'unblacklisted'
        flash(f'Doctor {action} successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Failed to update doctor status.', 'danger')
        print(f"Error: {e}")
    
    return redirect(url_for('admin.doctors'))


@admin_bp.route('/patients')
@login_required
@admin_required
def patients():
    """View all patients"""
    patients = Patient.query.join(User).filter(User.is_blacklisted == False).all()
    return render_template('admin/patients.html', patients=patients)


@admin_bp.route('/patients/<int:patient_id>/edit', methods=['GET', 'POST'])
@login_required
@admin_required
def edit_patient(patient_id):
    """Edit patient details"""
    patient = Patient.query.get_or_404(patient_id)
    
    if request.method == 'POST':
        patient.fullname = request.form.get('fullname', patient.fullname)
        patient.contact_number = request.form.get('contact_number', patient.contact_number)
        patient.date_of_birth = datetime.strptime(request.form.get('date_of_birth'), '%Y-%m-%d').date() if request.form.get('date_of_birth') else None
        patient.gender = request.form.get('gender', patient.gender)
        patient.address = request.form.get('address', patient.address)
        patient.emergency_contact = request.form.get('emergency_contact', patient.emergency_contact)
        patient.emergency_phone = request.form.get('emergency_phone', patient.emergency_phone)
        
        # Update user details
        if request.form.get('email'):
            patient.user.email = request.form.get('email')
        if request.form.get('password'):
            patient.user.set_password(request.form.get('password'))
        
        try:
            db.session.commit()
            flash('Patient updated successfully!', 'success')
            return redirect(url_for('admin.patients'))
        except Exception as e:
            db.session.rollback()
            flash('Failed to update patient.', 'danger')
            print(f"Error: {e}")
    
    return render_template('admin/edit_patient.html', patient=patient)


@admin_bp.route('/patients/<int:patient_id>/delete', methods=['POST'])
@login_required
@admin_required
def delete_patient(patient_id):
    """Delete patient"""
    patient = Patient.query.get_or_404(patient_id)
    try:
        # Soft delete - mark as inactive
        patient.user.is_active = False
        db.session.commit()
        flash('Patient deleted successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Failed to delete patient.', 'danger')
        print(f"Error: {e}")
    
    return redirect(url_for('admin.patients'))


@admin_bp.route('/patients/<int:patient_id>/blacklist', methods=['POST'])
@login_required
@admin_required
def blacklist_patient(patient_id):
    """Blacklist/unblacklist patient"""
    patient = Patient.query.get_or_404(patient_id)
    patient.user.is_blacklisted = not patient.user.is_blacklisted
    try:
        db.session.commit()
        action = 'blacklisted' if patient.user.is_blacklisted else 'unblacklisted'
        flash(f'Patient {action} successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Failed to update patient status.', 'danger')
        print(f"Error: {e}")
    
    return redirect(url_for('admin.patients'))


@admin_bp.route('/appointments')
@login_required
@admin_required
def appointments():
    """View all appointments"""
    status_filter = request.args.get('status', 'all')
    date_filter = request.args.get('date')
    
    query = Appointment.query
    
    if status_filter != 'all':
        query = query.filter(Appointment.status == status_filter)
    
    if date_filter:
        try:
            filter_date = datetime.strptime(date_filter, '%Y-%m-%d').date()
            query = query.filter(Appointment.appointment_date == filter_date)
        except:
            pass
    
    appointments = query.order_by(Appointment.appointment_date.desc(), Appointment.appointment_time).all()
    
    return render_template('admin/appointments.html', appointments=appointments, status_filter=status_filter, date_filter=date_filter)


@admin_bp.route('/appointments/<int:appointment_id>/view')
@login_required
@admin_required
def view_appointment(appointment_id):
    """View appointment details and patient history"""
    appointment = Appointment.query.get_or_404(appointment_id)
    
    # Get all appointments for this patient with this doctor
    patient_history = Appointment.query.filter(
        Appointment.patient_id == appointment.patient_id,
        Appointment.doctor_id == appointment.doctor_id,
        Appointment.status == 'Completed'
    ).order_by(Appointment.appointment_date.desc()).all()
    
    return render_template('admin/view_appointment.html', 
                         appointment=appointment, 
                         patient_history=patient_history)


@admin_bp.route('/search')
@login_required
@admin_required
def search():
    """Search for doctors, patients, or departments"""
    query = request.args.get('q', '').strip()
    search_type = request.args.get('type', 'all')  # 'all', 'doctor', 'patient', 'department'
    
    results = {
        'doctors': [],
        'patients': [],
        'departments': []
    }
    
    if query:
        if search_type in ['all', 'doctor']:
            results['doctors'] = Doctor.query.filter(
                or_(
                    Doctor.fullname.ilike(f'%{query}%'),
                    Doctor.specialization.ilike(f'%{query}%')
                )
            ).filter_by(is_active=True).all()
        
        if search_type in ['all', 'patient']:
            results['patients'] = Patient.query.join(User).filter(
                or_(
                    Patient.fullname.ilike(f'%{query}%'),
                    Patient.contact_number.ilike(f'%{query}%'),
                    User.email.ilike(f'%{query}%')
                )
            ).filter(User.is_blacklisted == False).all()
        
        if search_type in ['all', 'department']:
            results['departments'] = Department.query.filter(
                Department.name.ilike(f'%{query}%')
            ).all()
    
    return render_template('admin/search.html', results=results, query=query, search_type=search_type)




