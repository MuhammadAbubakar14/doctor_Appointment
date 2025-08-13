# myapp/views.py
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login, authenticate, logout
from django.contrib import messages
from .models import Doctor, Patient, Appointment
from .forms import AppointmentForm, RegistrationForm, ProfileForm
from django.contrib.auth.models import User
from django.core.mail import send_mail

def get_user_role(user):
    """Helper function to determine user role."""
    print(f"User: {user.username}, Has doctor: {hasattr(user, 'doctor')}, Has patient: {hasattr(user, 'patient')}")  # Debug
    if hasattr(user, 'doctor'):
        if user.doctor.is_approved:
            return 'doctor'
        else:
            return 'pending_doctor'
    elif hasattr(user, 'patient'):
        return 'patient'
    return None

@login_required
def dashboard(request):
    role = get_user_role(request.user)
    print(f"Dashboard view: role={role}")  # Debug
    if role is None:
        messages.warning(request, "Please assign a role (Patient or Doctor) in your profile.")
        return redirect('profile')
    if role == 'pending_doctor':
        messages.warning(request, "Your doctor account is pending admin approval. Please check back later.")
        appointments = []
    elif role == 'doctor':
        appointments = Appointment.objects.filter(doctor=request.user.doctor).order_by('appointment_date')
    elif role == 'patient':
        appointments = Appointment.objects.filter(patient=request.user.patient).order_by('appointment_date')
    else:
        appointments = []
    patients_count = Patient.objects.count()
    doctors_count = Doctor.objects.filter(is_approved=True).count()
    return render(request, 'dashboard.html', {
        'appointments': appointments,
        'role': role,
        'patients_count': patients_count,
        'doctors_count': doctors_count
    })

@login_required
def doctor_list(request):
    role = get_user_role(request.user)
    print(f"Doctor list view: role={role}")  # Debug
    doctors = Doctor.objects.filter(is_approved=True)
    return render(request, 'doctor_list.html', {'doctors': doctors, 'role': role})

@login_required
def book_appointment(request):
    role = get_user_role(request.user)
    print(f"Book appointment view: role={role}")  # Debug
    if role != 'patient':
        messages.error(request, "Only patients can book appointments.")
        return redirect('dashboard')
    
    doctor_id = request.GET.get('doctor_id')
    initial_data = {}
    if doctor_id:
        try:
            initial_data['doctor'] = Doctor.objects.get(id=doctor_id, is_approved=True)
        except Doctor.DoesNotExist:
            messages.error(request, "Selected doctor does not exist or is not approved.")
    
    if request.method == 'POST':
        form = AppointmentForm(request.POST)
        if form.is_valid():
            appointment = form.save(commit=False)
            appointment.patient = request.user.patient
            if not appointment.doctor.is_approved:
                messages.error(request, "Cannot book with an unapproved doctor.")
            else:
                overlapping = Appointment.objects.filter(
                    doctor=appointment.doctor,
                    appointment_date=appointment.appointment_date,
                    status='Scheduled'
                ).exists()
                if overlapping:
                    messages.error(request, "This time slot is already booked.")
                else:
                    appointment.save()
                    messages.success(request, "Appointment booked successfully!")
                    return redirect('dashboard')
    else:
        form = AppointmentForm(initial=initial_data)
    return render(request, 'book_appointment.html', {'form': form, 'role': role})

@login_required
def cancel_appointment(request, appointment_id):
    role = get_user_role(request.user)
    print(f"Cancel appointment view: role={role}")  # Debug
    appointment = get_object_or_404(Appointment, id=appointment_id)
    if role == 'patient' and request.user.patient == appointment.patient:
        if appointment.status == 'Scheduled':
            appointment.status = 'Cancelled'
            appointment.save()
            messages.success(request, "Appointment cancelled successfully!")
        else:
            messages.error(request, "Cannot cancel this appointment.")
    elif role == 'doctor' and request.user.doctor == appointment.doctor:
        if appointment.status == 'Scheduled':
            appointment.status = 'Cancelled'
            appointment.save()
            messages.success(request, "Appointment cancelled successfully!")
        else:
            messages.error(request, "Cannot cancel this appointment.")
    else:
        messages.error(request, "You cannot cancel this appointment.")
    return redirect('dashboard')

def register(request):
    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        if form.is_valid():
            user = User.objects.create_user(
                username=form.cleaned_data['username'],
                email=form.cleaned_data['email'],
                password=form.cleaned_data['password'],
                first_name=form.cleaned_data['first_name'],
                last_name=form.cleaned_data['last_name']
            )
            role = form.cleaned_data['role']
            phone = form.cleaned_data['phone']
            if role == 'patient':
                Patient.objects.create(
                    user=user,
                    date_of_birth=form.cleaned_data['date_of_birth'],
                    phone=phone,
                    address=form.cleaned_data['address']
                )
            elif role == 'doctor':
                Doctor.objects.create(
                    user=user,
                    specialty=form.cleaned_data['specialty'],
                    phone=phone,
                    bio=form.cleaned_data['bio'],
                    is_approved=False
                )
                messages.info(request, "Your doctor registration is pending admin approval.")
            user = authenticate(username=user.username, password=form.cleaned_data['password'])
            login(request, user)
            messages.success(request, "Registration successful!")
            return redirect('dashboard')
    else:
        form = RegistrationForm()
    return render(request, 'register.html', {'form': form})

@login_required
def profile(request):
    user = request.user
    role = get_user_role(user)
    print(f"Profile view: role={role}")  # Debug
    if role == 'pending_doctor':
        messages.warning(request, "Your profile is limited until admin approval.")
    if request.method == 'POST':
        form = ProfileForm(request.POST)
        if form.is_valid():
            user.first_name = form.cleaned_data['first_name']
            user.last_name = form.cleaned_data['last_name']
            user.email = form.cleaned_data['email']
            user.save()
            if role == 'patient' or role == 'pending_doctor':
                if role == 'patient':
                    patient = user.patient
                    patient.date_of_birth = form.cleaned_data['date_of_birth']
                    patient.phone = form.cleaned_data['phone']
                    patient.address = form.cleaned_data['address']
                    patient.save()
                elif role == 'pending_doctor' or role == 'doctor':
                    doctor = user.doctor
                    doctor.specialty = form.cleaned_data['specialty']
                    doctor.phone = form.cleaned_data['phone']
                    doctor.bio = form.cleaned_data['bio']
                    doctor.save()
            messages.success(request, "Profile updated successfully!")
            return redirect('profile')
        else:
            messages.error(request, "Please correct the errors below.")
            return render(request, 'profile.html', {'form': form, 'role': role})
    else:
        initial_data = {
            'first_name': user.first_name,
            'last_name': user.last_name,
            'email': user.email,
        }
        if role == 'patient':
            patient = user.patient
            initial_data.update({
                'phone': patient.phone,
                'date_of_birth': patient.date_of_birth,
                'address': patient.address,
            })
        elif role == 'pending_doctor' or role == 'doctor':
            doctor = user.doctor
            initial_data.update({
                'phone': doctor.phone,
                'specialty': doctor.specialty,
                'bio': doctor.bio,
            })
        form = ProfileForm(initial=initial_data)
    return render(request, 'profile.html', {'form': form, 'role': role})


def custom_logout(request):
    print(f"Logging out user: {request.user.username}")  # Debug
    logout(request)
    request.session.flush()  # Ensure session clears
    print("User logged out, redirecting to login")  # Debug
    messages.success(request, "You have been logged out.")
    return redirect('login')