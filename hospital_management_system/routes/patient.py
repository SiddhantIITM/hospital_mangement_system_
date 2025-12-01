"""
Patient routes
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from models import db, Patient, Doctor, Appointment, Treatment, Department, DoctorAvailability
from utils.decorators import patient_required
from datetime import datetime, date, timedelta
from sqlalchemy import or_

patient_bp = Blueprint('patient', __name__)


@patient_bp.route('/')
@patient_bp.route('/dashboard')
@login_required
@patient_required
def dashboard():
    """Patient dashboard"""
    patient = Patient.query.filter_by(user_id=current_user.id).first_or_404()
    
    # Get all departments
    departments = Department.query.all()
    
    # Get upcoming appointments
    upcoming_appointments = Appointment.query.filter(
        Appointment.patient_id == patient.id,
        Appointment.status == 'Booked',
        Appointment.appointment_date >= date.today()
    ).order_by(Appointment.appointment_date, Appointment.appointment_time).all()
    
    return render_template('patient/dashboard.html',
                         patient=patient,
                         departments=departments,
                         upcoming_appointments=upcoming_appointments)


@patient_bp.route('/departments')
@login_required
@patient_required
def departments():
    """View all departments"""
    departments = Department.query.all()
    return render_template('patient/departments.html', departments=departments)


@patient_bp.route('/departments/<int:department_id>')
@login_required
@patient_required
def department_details(department_id):
    """View department details and doctors"""
    department = Department.query.get_or_404(department_id)
    doctors = Doctor.query.filter_by(
        department_id=department_id,
        is_active=True
    ).all()
    
    return render_template('patient/department_details.html',
                         department=department,
                         doctors=doctors)


@patient_bp.route('/doctors/<int:doctor_id>')
@login_required
@patient_required
def doctor_details(doctor_id):
    """View doctor details"""
    doctor = Doctor.query.get_or_404(doctor_id)
    
    if not doctor.is_active:
        flash('Doctor not available.', 'danger')
        return redirect(url_for('patient.departments'))
    
    return render_template('patient/doctor_details.html', doctor=doctor)


@patient_bp.route('/doctors/<int:doctor_id>/availability')
@login_required
@patient_required
def doctor_availability(doctor_id):
    """View doctor availability and book appointment"""
    doctor = Doctor.query.get_or_404(doctor_id)
    patient = Patient.query.filter_by(user_id=current_user.id).first_or_404()
    
    if not doctor.is_active:
        flash('Doctor not available.', 'danger')
        return redirect(url_for('patient.departments'))
    
    # Get availability for next 7 days
    today = date.today()
    week_dates = [today + timedelta(days=i) for i in range(7)]
    
    availabilities = {}
    for d in week_dates:
        avail = DoctorAvailability.query.filter_by(
            doctor_id=doctor.id,
            date=d
        ).first()
        availabilities[d] = avail
    
    # Get booked slots for this doctor
    booked_slots = {}
    appointments = Appointment.query.filter(
        Appointment.doctor_id == doctor.id,
        Appointment.status == 'Booked',
        Appointment.appointment_date >= today,
        Appointment.appointment_date <= week_dates[-1]
    ).all()
    
    for apt in appointments:
        date_key = apt.appointment_date
        if date_key not in booked_slots:
            booked_slots[date_key] = []
        booked_slots[date_key].append(apt.appointment_time.strftime('%H:%M'))
    
    return render_template('patient/doctor_availability.html',
                         doctor=doctor,
                         patient=patient,
                         week_dates=week_dates,
                         availabilities=availabilities,
                         booked_slots=booked_slots)


@patient_bp.route('/appointments/book', methods=['POST'])
@login_required
@patient_required
def book_appointment():
    """Book an appointment"""
    patient = Patient.query.filter_by(user_id=current_user.id).first_or_404()
    
    doctor_id = request.form.get('doctor_id')
    appointment_date = request.form.get('appointment_date')
    appointment_time = request.form.get('appointment_time')
    visit_type = request.form.get('visit_type', 'In-person')
    
    if not all([doctor_id, appointment_date, appointment_time]):
        flash('Please provide all required information.', 'danger')
        return redirect(url_for('patient.dashboard'))
    
    doctor = Doctor.query.get_or_404(doctor_id)
    
    if not doctor.is_active:
        flash('Doctor is not available.', 'danger')
        return redirect(url_for('patient.dashboard'))
    
    try:
        # Parse date and time
        apt_date = datetime.strptime(appointment_date, '%Y-%m-%d').date()
        apt_time = datetime.strptime(appointment_time, '%H:%M').time()
        
        # Check if date is in the past
        if apt_date < date.today():
            flash('Cannot book appointments in the past.', 'danger')
            return redirect(url_for('patient.doctor_availability', doctor_id=doctor_id))
        
        # Check doctor availability for the requested date
        availability = DoctorAvailability.query.filter_by(
            doctor_id=doctor_id,
            date=apt_date
        ).first()
        
        if not availability:
            flash('Doctor has not set availability for this date. Please choose another date.', 'danger')
            return redirect(url_for('patient.doctor_availability', doctor_id=doctor_id))
        
        if not availability.is_available:
            flash('Doctor is not available on this date.', 'danger')
            return redirect(url_for('patient.doctor_availability', doctor_id=doctor_id))
        
        # Validate appointment time is within available slots
        time_valid = False
        
        # Check morning slot
        if availability.morning_start and availability.morning_end:
            if availability.morning_start <= apt_time <= availability.morning_end:
                time_valid = True
        
        # Check evening slot (if morning not valid)
        if not time_valid and availability.evening_start and availability.evening_end:
            if availability.evening_start <= apt_time <= availability.evening_end:
                time_valid = True
        
        if not time_valid:
            flash('The selected time is not within the doctor\'s available hours. Please choose an available time slot.', 'danger')
            return redirect(url_for('patient.doctor_availability', doctor_id=doctor_id))
        
        # Check if slot is already booked
        existing = Appointment.query.filter_by(
            doctor_id=doctor_id,
            appointment_date=apt_date,
            appointment_time=apt_time,
            status='Booked'
        ).first()
        
        if existing:
            flash('This time slot is already booked. Please choose another.', 'danger')
            return redirect(url_for('patient.doctor_availability', doctor_id=doctor_id))
        
        # Create appointment
        appointment = Appointment(
            patient_id=patient.id,
            doctor_id=doctor_id,
            appointment_date=apt_date,
            appointment_time=apt_time,
            visit_type=visit_type,
            status='Booked'
        )
        
        db.session.add(appointment)
        db.session.commit()
        flash('Appointment booked successfully!', 'success')
        return redirect(url_for('patient.appointments'))
        
    except ValueError as e:
        flash('Invalid date or time format.', 'danger')
        print(f"Error: {e}")
    except Exception as e:
        db.session.rollback()
        flash('Failed to book appointment.', 'danger')
        print(f"Error: {e}")
    
    return redirect(url_for('patient.doctor_availability', doctor_id=doctor_id))


@patient_bp.route('/appointments')
@login_required
@patient_required
def appointments():
    """View all appointments"""
    patient = Patient.query.filter_by(user_id=current_user.id).first_or_404()
    
    status_filter = request.args.get('status', 'all')
    
    query = Appointment.query.filter(Appointment.patient_id == patient.id)
    
    if status_filter != 'all':
        query = query.filter(Appointment.status == status_filter)
    
    appointments = query.order_by(Appointment.appointment_date.desc(), Appointment.appointment_time).all()
    
    return render_template('patient/appointments.html',
                         appointments=appointments,
                         status_filter=status_filter)


@patient_bp.route('/appointments/<int:appointment_id>/cancel', methods=['POST'])
@login_required
@patient_required
def cancel_appointment(appointment_id):
    """Cancel appointment"""
    patient = Patient.query.filter_by(user_id=current_user.id).first_or_404()
    appointment = Appointment.query.get_or_404(appointment_id)
    
    if appointment.patient_id != patient.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('patient.dashboard'))
    
    if appointment.status != 'Booked':
        flash('Only booked appointments can be cancelled.', 'danger')
        return redirect(url_for('patient.appointments'))
    
    appointment.status = 'Cancelled'
    # updated_at will be automatically updated by SQLAlchemy's onupdate
    
    try:
        db.session.commit()
        flash('Appointment cancelled successfully!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Failed to cancel appointment.', 'danger')
        print(f"Error: {e}")
    
    return redirect(url_for('patient.appointments'))


@patient_bp.route('/history')
@login_required
@patient_required
def history():
    """View patient history"""
    patient = Patient.query.filter_by(user_id=current_user.id).first_or_404()
    
    # Get all completed appointments
    appointments = Appointment.query.filter(
        Appointment.patient_id == patient.id,
        Appointment.status == 'Completed'
    ).order_by(Appointment.appointment_date.desc()).all()
    
    return render_template('patient/history.html',
                         patient=patient,
                         appointments=appointments)


@patient_bp.route('/profile', methods=['GET', 'POST'])
@login_required
@patient_required
def profile():
    """View and edit patient profile"""
    patient = Patient.query.filter_by(user_id=current_user.id).first_or_404()
    
    if request.method == 'POST':
        patient.fullname = request.form.get('fullname', patient.fullname)
        patient.contact_number = request.form.get('contact_number', patient.contact_number)
        
        if request.form.get('date_of_birth'):
            try:
                patient.date_of_birth = datetime.strptime(request.form.get('date_of_birth'), '%Y-%m-%d').date()
            except:
                pass
        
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
            flash('Profile updated successfully!', 'success')
            return redirect(url_for('patient.profile'))
        except Exception as e:
            db.session.rollback()
            flash('Failed to update profile.', 'danger')
            print(f"Error: {e}")
    
    return render_template('patient/profile.html', patient=patient)


@patient_bp.route('/search')
@login_required
@patient_required
def search():
    """Search for doctors or departments"""
    query = request.args.get('q', '').strip()
    search_type = request.args.get('type', 'all')  # 'all', 'doctor', 'department'
    
    results = {
        'doctors': [],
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
        
        if search_type in ['all', 'department']:
            results['departments'] = Department.query.filter(
                Department.name.ilike(f'%{query}%')
            ).all()
    
    return render_template('patient/search.html',
                         results=results,
                         query=query,
                         search_type=search_type)

