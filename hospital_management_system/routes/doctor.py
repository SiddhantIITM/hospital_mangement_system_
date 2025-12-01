"""
Doctor routes
"""
from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_required, current_user
from models import db, Doctor, Appointment, Treatment, DoctorAvailability, Patient
from utils.decorators import doctor_required
from datetime import datetime, date, timedelta

doctor_bp = Blueprint('doctor', __name__)


@doctor_bp.route('/')
@doctor_bp.route('/dashboard')
@login_required
@doctor_required
def dashboard():
    """Doctor dashboard"""
    doctor = Doctor.query.filter_by(user_id=current_user.id).first_or_404()
    
    # Get today's date
    today = date.today()
    week_end = today + timedelta(days=7)
    
    # Get upcoming appointments for today and next 7 days
    upcoming_appointments = Appointment.query.filter(
        Appointment.doctor_id == doctor.id,
        Appointment.status == 'Booked',
        Appointment.appointment_date >= today,
        Appointment.appointment_date <= week_end
    ).order_by(Appointment.appointment_date, Appointment.appointment_time).all()
    
    # Get all assigned patients (patients who have appointments with this doctor)
    assigned_patients = Patient.query.join(Appointment).filter(
        Appointment.doctor_id == doctor.id
    ).distinct().all()
    
    return render_template('doctor/dashboard.html',
                         doctor=doctor,
                         upcoming_appointments=upcoming_appointments,
                         assigned_patients=assigned_patients)


@doctor_bp.route('/appointments')
@login_required
@doctor_required
def appointments():
    """View all appointments"""
    doctor = Doctor.query.filter_by(user_id=current_user.id).first_or_404()
    
    status_filter = request.args.get('status', 'all')
    date_filter = request.args.get('date')
    
    query = Appointment.query.filter(Appointment.doctor_id == doctor.id)
    
    if status_filter != 'all':
        query = query.filter(Appointment.status == status_filter)
    
    if date_filter:
        try:
            filter_date = datetime.strptime(date_filter, '%Y-%m-%d').date()
            query = query.filter(Appointment.appointment_date == filter_date)
        except:
            pass
    
    appointments = query.order_by(Appointment.appointment_date.desc(), Appointment.appointment_time).all()
    
    return render_template('doctor/appointments.html', 
                         appointments=appointments, 
                         status_filter=status_filter, 
                         date_filter=date_filter)


@doctor_bp.route('/appointments/<int:appointment_id>/update', methods=['GET', 'POST'])
@login_required
@doctor_required
def update_appointment(appointment_id):
    """Update appointment status and patient history"""
    doctor = Doctor.query.filter_by(user_id=current_user.id).first_or_404()
    appointment = Appointment.query.get_or_404(appointment_id)
    
    # Verify appointment belongs to this doctor
    if appointment.doctor_id != doctor.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('doctor.dashboard'))
    
    if request.method == 'POST':
        # Update appointment status
        new_status = request.form.get('status')
        if new_status in ['Booked', 'Completed', 'Cancelled']:
            appointment.status = new_status
            # updated_at will be automatically updated by SQLAlchemy's onupdate
        
        # If completed, create/update treatment record
        if new_status == 'Completed':
            visit_type = request.form.get('visit_type')
            tests_done = request.form.get('tests_done')
            diagnosis = request.form.get('diagnosis')
            prescription = request.form.get('prescription')
            medicines = request.form.get('medicines')
            notes = request.form.get('notes')
            
            if diagnosis:  # Diagnosis is required
                treatment = Treatment.query.filter_by(appointment_id=appointment.id).first()
                
                if treatment:
                    # Update existing treatment
                    treatment.visit_type = visit_type
                    treatment.tests_done = tests_done
                    treatment.diagnosis = diagnosis
                    treatment.prescription = prescription
                    treatment.medicines = medicines
                    treatment.notes = notes
                    # updated_at will be automatically updated by SQLAlchemy's onupdate
                else:
                    # Create new treatment
                    treatment = Treatment(
                        appointment_id=appointment.id,
                        visit_type=visit_type,
                        tests_done=tests_done,
                        diagnosis=diagnosis,
                        prescription=prescription,
                        medicines=medicines,
                        notes=notes
                    )
                    db.session.add(treatment)
        
        try:
            db.session.commit()
            flash('Appointment updated successfully!', 'success')
            return redirect(url_for('doctor.appointments'))
        except Exception as e:
            db.session.rollback()
            flash('Failed to update appointment.', 'danger')
            print(f"Error: {e}")
    
    # Get existing treatment if any
    treatment = Treatment.query.filter_by(appointment_id=appointment.id).first()
    
    return render_template('doctor/update_appointment.html', 
                         appointment=appointment, 
                         treatment=treatment)


@doctor_bp.route('/appointments/<int:appointment_id>/complete', methods=['POST'])
@login_required
@doctor_required
def complete_appointment(appointment_id):
    """Mark appointment as completed"""
    doctor = Doctor.query.filter_by(user_id=current_user.id).first_or_404()
    appointment = Appointment.query.get_or_404(appointment_id)
    
    if appointment.doctor_id != doctor.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('doctor.dashboard'))
    
    appointment.status = 'Completed'
    # updated_at will be automatically updated by SQLAlchemy's onupdate
    
    try:
        db.session.commit()
        flash('Appointment marked as completed!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Failed to update appointment.', 'danger')
        print(f"Error: {e}")
    
    return redirect(url_for('doctor.appointments'))


@doctor_bp.route('/appointments/<int:appointment_id>/cancel', methods=['POST'])
@login_required
@doctor_required
def cancel_appointment(appointment_id):
    """Cancel appointment"""
    doctor = Doctor.query.filter_by(user_id=current_user.id).first_or_404()
    appointment = Appointment.query.get_or_404(appointment_id)
    
    if appointment.doctor_id != doctor.id:
        flash('Access denied.', 'danger')
        return redirect(url_for('doctor.dashboard'))
    
    appointment.status = 'Cancelled'
    # updated_at will be automatically updated by SQLAlchemy's onupdate
    
    try:
        db.session.commit()
        flash('Appointment cancelled!', 'success')
    except Exception as e:
        db.session.rollback()
        flash('Failed to cancel appointment.', 'danger')
        print(f"Error: {e}")
    
    return redirect(url_for('doctor.appointments'))


@doctor_bp.route('/patients/<int:patient_id>/history')
@login_required
@doctor_required
def view_patient_history(patient_id):
    """View patient history"""
    doctor = Doctor.query.filter_by(user_id=current_user.id).first_or_404()
    patient = Patient.query.get_or_404(patient_id)
    
    # Get all completed appointments with this patient
    appointments = Appointment.query.filter(
        Appointment.doctor_id == doctor.id,
        Appointment.patient_id == patient.id,
        Appointment.status == 'Completed'
    ).order_by(Appointment.appointment_date.desc()).all()
    
    return render_template('doctor/patient_history.html', 
                         patient=patient, 
                         doctor=doctor,
                         appointments=appointments)


@doctor_bp.route('/availability', methods=['GET', 'POST'])
@login_required
@doctor_required
def availability():
    """Provide availability for next 7 days"""
    doctor = Doctor.query.filter_by(user_id=current_user.id).first_or_404()
    
    if request.method == 'POST':
        # Get today's date
        today = date.today()
        
        # Process availability for next 7 days
        for i in range(7):
            current_date = today + timedelta(days=i)
            date_str = current_date.strftime('%Y-%m-%d')
            
            morning_start = request.form.get(f'morning_start_{i}')
            morning_end = request.form.get(f'morning_end_{i}')
            evening_start = request.form.get(f'evening_start_{i}')
            evening_end = request.form.get(f'evening_end_{i}')
            
            # Check if availability exists for this date
            availability = DoctorAvailability.query.filter_by(
                doctor_id=doctor.id,
                date=current_date
            ).first()
            
            if morning_start and morning_end:
                if availability:
                    # Update existing
                    availability.morning_start = datetime.strptime(morning_start, '%H:%M').time()
                    availability.morning_end = datetime.strptime(morning_end, '%H:%M').time()
                    if evening_start and evening_end:
                        availability.evening_start = datetime.strptime(evening_start, '%H:%M').time()
                        availability.evening_end = datetime.strptime(evening_end, '%H:%M').time()
                    else:
                        availability.evening_start = None
                        availability.evening_end = None
                else:
                    # Create new
                    availability = DoctorAvailability(
                        doctor_id=doctor.id,
                        date=current_date,
                        morning_start=datetime.strptime(morning_start, '%H:%M').time(),
                        morning_end=datetime.strptime(morning_end, '%H:%M').time()
                    )
                    if evening_start and evening_end:
                        availability.evening_start = datetime.strptime(evening_start, '%H:%M').time()
                        availability.evening_end = datetime.strptime(evening_end, '%H:%M').time()
                    
                    db.session.add(availability)
        
        try:
            db.session.commit()
            flash('Availability updated successfully!', 'success')
            return redirect(url_for('doctor.dashboard'))
        except Exception as e:
            db.session.rollback()
            flash('Failed to update availability.', 'danger')
            print(f"Error: {e}")
    
    # Get existing availability for next 7 days
    today = date.today()
    week_dates = [today + timedelta(days=i) for i in range(7)]
    
    availabilities = {}
    for d in week_dates:
        avail = DoctorAvailability.query.filter_by(
            doctor_id=doctor.id,
            date=d
        ).first()
        availabilities[d] = avail
    
    return render_template('doctor/availability.html', 
                         doctor=doctor,
                         week_dates=week_dates,
                         availabilities=availabilities)



