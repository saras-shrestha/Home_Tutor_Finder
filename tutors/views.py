from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.urls import reverse
from core.models import Grade, Subject, GradeSubject, Location, Region
from students.models import StudentProfile
from .models import Qualification, TutorTeaching, TutorAvailability, TutorRequest
from django.http import JsonResponse
from django.utils import timezone 
from .forms import TutorAvailabilityForm 
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q, Count, Prefetch, OuterRef, Subquery, F
from django.template.loader import render_to_string
from django.views.decorators.http import require_POST
from django.core.exceptions import ValidationError
from notifications.utils import notify_admins
from notifications.utils import create_notification
from django.urls import reverse


# Create your views here.

@login_required
def tutor_dashboard(request):
    if request.user.role != "tutor":
        return redirect("home")

    else:
        profile = request.user.tutor_profile

        if not profile.profile_completed:
            from django.contrib import messages

            return render(
                request,
                "tutors/tutor_dashboard.html",
                {
                    "profile_incomplete": True,
                    "profile": profile
                }
            )
        
        else:

            return render(
                request,
                "tutors/tutor_dashboard.html",
                {
                    "profile_incomplete": False,
                    "profile": profile
                }
            )

@login_required
def tutor_profile(request):
    tutor = request.user.tutor_profile
    if request.method=="POST":
        section = request.POST.get("section")
        # Step 1: Personal Information
        if section == "personal":
            tutor.full_name = request.POST.get('full_name')
            tutor.gender = request.POST.get('gender')
            tutor.phone = request.POST.get('phone') 
            if "profile_picture" in request.FILES:
                tutor.profile_picture = request.FILES["profile_picture"]
            if tutor.current_step<2:                
                tutor.current_step = 2
            tutor.save()
            return JsonResponse({
                "success": True,
                "next_step": 2,
            })
        
        # Step 2: Location
        elif section == "location":

            region_id = request.POST.get("region")
            district_id = request.POST.get("district")
            city_id = request.POST.get("city")
            address = request.POST.get("address")
            latitude = request.POST.get("latitude")
            longitude = request.POST.get("longitude")

            # Basic validation
            if not region_id or not district_id or not city_id:
                return JsonResponse({
                    "success": False,
                    "message": "Please select region, district and city."
                })

            if not address:
                return JsonResponse({
                    "success": False,
                    "message": "Please enter your address."
                })

            # If location already exists, update it
            if tutor.location:

                location = tutor.location

                location.region_id = region_id
                location.district_id = district_id
                location.city_id = city_id
                location.address = address
                location.latitude = latitude or None
                location.longitude = longitude or None

                location.save()

            # Otherwise create a new location
            else:

                location = Location.objects.create(
                    region_id=region_id,
                    district_id=district_id,
                    city_id=city_id,
                    address=address,
                    latitude=latitude or None,
                    longitude=longitude or None
                )

                tutor.location = location
            if tutor.current_step<3: 
                tutor.current_step = 3
            tutor.save()

            return JsonResponse({
                "success": True,
                "message": "Location saved successfully.",
                "next_step": 3
            })
        # Step 3: About
        elif section == "about": 
            tutor.description = request.POST.get("description")

            if tutor.current_step<4: 
                tutor.current_step = 4           
            tutor.save()

            return JsonResponse({
                "success": True,
                "next_step": 4
            })
        
        # Step 4: Qualification
        elif section == "qualification":

            qualification, created = Qualification.objects.get_or_create(
                tutor=tutor
            )

            qualification.highest_qualification = request.POST.get(
                "high_qualification"
            )

            qualification.study_field = request.POST.get(
                "study_field"
            )

            qualification.degree_name = request.POST.get(
                "degree_name"
            )

            qualification.college = request.POST.get(
                "college_name"
            )

            qualification.university = request.POST.get(
                "university"
            )

            qualification.country = request.POST.get(
                "study_country"
            )

            gpa = request.POST.get("tutor_gpa")

            qualification.gpa = gpa if gpa else None

            qualification.save()

            if tutor.current_step<5: 
                tutor.current_step = 5
            tutor.save()

            return JsonResponse({
                "success": True,
                "message": "Qualification saved successfully.",
                "next_step": 5
            })
        # Step 5: Certification
        if section == "certification":
            if "certificate" in request.FILES:
                tutor.certificate = request.FILES["certificate"]
            if tutor.current_step<6: 
                tutor.current_step = 6
            tutor.save()

            return JsonResponse({
                "success": True,
                "next_step": 6
            })
        
        # STEP 6 - CV and FINAL
        elif section == "cv":

            cv = request.FILES.get("cv")

            if not cv:
                return JsonResponse({
                    "success": False,
                    "message": "Please upload your CV."
                })

            # Check whether this is the first completion
            first_completion = not tutor.profile_completed

            tutor.cv = cv
            tutor.profile_completed = True
            tutor.profile_completed_at= timezone.now()
            tutor.current_step = 7
            tutor.save()
            
            # Notify admins only on the first completion
            if first_completion:
                notify_admins(
                    title="New Tutor Profile Completed",
                    message=f"{tutor.full_name} has completed their tutor profile. Please review it.",
                    notification_type="profile_completed",
                    sender=request.user,
                    link=reverse("tutors_approval") 
                )

            return JsonResponse({
                "success": True,
                "completed": True,
                "redirect_url": reverse("tutor_dashboard")
            })

    regions=Region.objects.all();
    return render(
        request,
        "tutors/profile.html",
        {
            "tutor": tutor,
            "regions": regions,
            "current_step": tutor.current_step
        }
    )


@login_required
def availability_list(request):

    tutor = request.user.tutor_profile

    teaching_profiles = TutorTeaching.objects.filter(
        tutor=request.user.tutor_profile
    ).annotate(
        active_availability_count=Count(
            'availabilities',
            filter=Q(availabilities__is_active=True)
        )
    ).prefetch_related('availabilities')

    # Calculate total active slots
    active_slots = sum(
        t.active_availability_count for t in teaching_profiles
    )
    # Count teaching profiles without active availability
    profiles_without_availability = sum(
        1 for t in teaching_profiles
        if t.active_availability_count == 0
    )

    context = {
        'teaching_profiles': teaching_profiles,
        'active_slots': active_slots,
        'profiles_without_availability': profiles_without_availability,
    }

    return render(
        request,
        'tutors/availability/availability-list.html',
        context
    )

@login_required
def manage_availability(request, teaching_id):

    tutor = request.user.tutor_profile

    teaching = get_object_or_404(
        TutorTeaching,
        id=teaching_id,
        tutor=tutor
    )

    if request.method == 'POST':

        form = TutorAvailabilityForm(request.POST)

        if form.is_valid():

            availability = form.save(commit=False)
            availability.tutor_teaching = teaching

            try:
                availability.full_clean()
                availability.save()

                messages.success(
                    request,
                    'Availability added successfully!'
                )

                return redirect(
                    'manage_availability',
                    teaching_id=teaching.id
                )

            except ValidationError as e:
                form.add_error(None, e)

    else:
        form = TutorAvailabilityForm()

    availabilities = teaching.availabilities.all()

    return render(
        request,
        'tutors/availability/manage-availability.html',
        {
            'teaching': teaching,
            'form': form,
            'availabilities': availabilities,
        }
    )

@login_required
def edit_availability(request, teaching_id, availability_id):

    tutor = request.user.tutor_profile

    teaching = get_object_or_404(
        TutorTeaching,
        id=teaching_id,
        tutor=tutor
    )

    availability = get_object_or_404(
        TutorAvailability,
        id=availability_id,
        tutor_teaching=teaching
    )

    if request.method == 'POST':

        form = TutorAvailabilityForm(
            request.POST,
            instance=availability
        )

        if form.is_valid():

            try:
                updated = form.save(commit=False)
                updated.full_clean()
                updated.save()

                messages.success(
                    request,
                    'Availability updated successfully!'
                )

                return redirect(
                    'manage_availability',
                    teaching_id=teaching.id
                )

            except Exception as e:
                form.add_error(None, str(e))

    else:
        form = TutorAvailabilityForm(instance=availability)

    return render(
        request,
        'tutors/availability/edit-availability.html',
        {
            'teaching': teaching,
            'form': form,
            'availability': availability,
        }
    )


@login_required
@require_POST
def delete_availability(request, teaching_id, availability_id):

    tutor = request.user.tutor_profile

    teaching = get_object_or_404(
        TutorTeaching,
        id=teaching_id,
        tutor=tutor
    )

    availability = get_object_or_404(
        TutorAvailability,
        id=availability_id,
        tutor_teaching=teaching
    )

    availability.delete()

    messages.success(
        request,
        'Availability deleted successfully!'
    )

    return redirect(
        'manage_availability',
        teaching_id=teaching.id
    )


@login_required
@require_POST
def toggle_availability(request, teaching_id, availability_id):

    tutor = request.user.tutor_profile

    teaching = get_object_or_404(
        TutorTeaching,
        id=teaching_id,
        tutor=tutor
    )

    availability = get_object_or_404(
        TutorAvailability,
        id=availability_id,
        tutor_teaching=teaching
    )

    availability.is_active = not availability.is_active

    try:
        availability.full_clean()
        availability.save()

        messages.success(
            request,
            'Availability status updated successfully!'
        )

    except Exception as e:
        messages.error(request, str(e))

    return redirect(
        'manage_availability',
        teaching_id=teaching.id
    )

# Manage Location
def manage_location(request):
    tutor = request.user.tutor_profile
    
    if request.method=="POST":
        region_id = request.POST.get("region")
        district_id = request.POST.get("district")
        city_id = request.POST.get("city")
        address = request.POST.get("address")
        latitude = request.POST.get("latitude")
        longitude = request.POST.get("longitude")     

        # If location already exists, update it
        if tutor.location:

            location = tutor.location

            location.region_id = region_id
            location.district_id = district_id
            location.city_id = city_id
            location.address = address
            location.latitude = latitude or None
            location.longitude = longitude or None

            location.save()

            # Otherwise create a new location
        else:

            location = Location.objects.create(
                region_id=region_id,
                district_id=district_id,
                city_id=city_id,
                address=address,
                latitude=latitude or None,
                longitude=longitude or None
            )

            tutor.location = location
        tutor.save()
        return redirect('tutor_dashboard')

    regions=Region.objects.all();
    return render(
        request,
        "tutors/location/location.html",
        {
            "tutor": tutor,
            "regions": regions
        }
    )

def teaching_fees(request):
    grades = Grade.objects.all()
    tutor = request.user.tutor_profile

    if request.method == "POST":
        grade=request.POST.get("grade")
        subject=request.POST.get("subject")
        fee = request.POST.get("fee")
        fee_type = request.POST.get("feeType")

        if grade and subject and fee and fee_type:
            grade_subject = get_object_or_404(
                GradeSubject,
                grade_id=grade,
                subject_id=subject
            )

            TutorTeaching.objects.update_or_create(
                tutor=tutor,
                grade_subject=grade_subject,
                defaults={
                    'fee': fee,
                    'fee_type': fee_type,
                }
            )

            return redirect('teaching_fees')

    fee_structures = TutorTeaching.objects.filter(tutor=tutor)

    return render(request, "tutors/fees/teaching_fees.html", {
        'grades': grades,
        'fee_types': TutorTeaching.FeeType.choices,
        'fee_structures': fee_structures,
    })

# Json for respective subjects of selected grade
def get_subjects(request, grade_id):
    subjects = GradeSubject.objects.filter(
            grade_id=grade_id
        ).select_related('subject').order_by('subject__name')

    subject_data = [
        {
            'id': subject.subject.id,
            'name': subject.subject.name
        }
        for subject in subjects
    ]
    return JsonResponse(subject_data, safe=False)

@login_required
def edit_fee_structure(request, pk):
    tutor = request.user.tutor_profile

    fee_structure = get_object_or_404(
        TutorTeaching, pk=pk, tutor=tutor
    )

    if request.method == "POST":
        fee = request.POST.get('fee')
        fee_type = request.POST.get('feeType')

        if fee and fee_type:
            fee_structure.fee = fee
            fee_structure.fee_type = fee_type
            fee_structure.save()

            return redirect('teaching_fees')
        
    return render(request, 'tutors/fees/edit_fee_structure.html', {
        # 'form': form,
        'fee_structure': fee_structure,
        'fee_types': TutorTeaching.FeeType.choices
    })


@login_required
def delete_fee_structure(request, pk):
    tutor = request.user.tutor_profile

    fee_structure = get_object_or_404(
        TutorTeaching, pk=pk, tutor=tutor
    )

    if request.method == 'POST':
        fee_structure.delete()
        messages.success(request, 'Fee structure deleted.')

    return redirect('teaching_fees')

@login_required
def pending_student_request(request):
    tutor = request.user.tutor_profile
    pending_requests = TutorRequest.objects.filter(
        tutor_teaching__tutor=tutor,
        status='pending'
    ).select_related(
        'student',
        'student__user',
        'tutor_teaching__grade_subject__grade',
        'tutor_teaching__grade_subject__subject'
    )
    paginator = Paginator(pending_requests, 5)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)
        
    context={
        "pending_requests":page_obj,
    }    
    return render(request, 'tutors/teaching_management/pending-request.html', context)

@login_required
def respond_student_request(request, request_id):

    if request.method == 'POST':

        tutor = request.user.tutor_profile

        tutor_request = get_object_or_404(
            TutorRequest,
            id=request_id,
            tutor_teaching__tutor=tutor,
            status='pending'
        )

        status = request.POST.get('status')

        if status not in ['accepted', 'rejected']:
            messages.error(request, "Invalid action.")
            return redirect('pending_request')

        tutor_request.status = status
        tutor_request.responded_at = timezone.now()
        tutor_request.save()
        

        # Notifying student for their request
        # notification part starts
        # accepted
        tutor_name = request.user.tutor_profile.full_name
        if tutor_request.status == "accepted":
            
            create_notification(
                recipient=tutor_request.student.user,
                sender=request.user,
                notification_type='request_accepted',
                title='Your Tutor Request Accepted',
                message=f"Mr. {tutor_name} accepted your request for {tutor_request.tutor_teaching.grade_subject.grade} - {tutor_request.tutor_teaching.grade_subject.subject}.",
                link=reverse("tutor_requests"),
            )   

        # rejected
        if tutor_request.status == "rejected":
            
            create_notification(
                recipient=tutor_request.student.user,
                sender=request.user,
                notification_type='request_rejected',
                title='Your Tutor Request Rejected',
                message=f"Mr. {tutor_name} rejected your request for {tutor_request.tutor_teaching.grade_subject.grade} - {tutor_request.tutor_teaching.grade_subject.subject}.",
                link=reverse("tutor_requests"),
            )       
        # notification part ends

        messages.success(request, f"Request {status} successfully.")

    return redirect('pending_request')
    

@login_required
def accepted_student_request(request):

    tutor = request.user.tutor_profile

    #Accepted but Not Started student's request
    accepted_students = TutorRequest.objects.filter(
        tutor_teaching__tutor=tutor,
        status='accepted'
    ).select_related(
        'student',
        'student__user',
        'tutor_teaching',
        'tutor_teaching__grade_subject',
        'tutor_teaching__grade_subject__grade',
        'tutor_teaching__grade_subject__subject'
    ).order_by('-responded_at')
    
    # In Progress request
    started_students = TutorRequest.objects.filter(
        tutor_teaching__tutor=tutor,
        status='in_progress'
    ).select_related(
        'student',
        'student__user',
        'tutor_teaching',
        'tutor_teaching__grade_subject',
        'tutor_teaching__grade_subject__grade',
        'tutor_teaching__grade_subject__subject'
    ).order_by('-teaching_started_at')

    # Teaching completed request
    completed_students = TutorRequest.objects.filter(
        tutor_teaching__tutor=tutor,
        status='completed'
    ).select_related(
        'student',
        'student__user',
        'tutor_teaching',
        'tutor_teaching__grade_subject',
        'tutor_teaching__grade_subject__grade',
        'tutor_teaching__grade_subject__subject'
    ).order_by('-teaching_completed_at')
    
    # Counts for sumary table
    not_started_count = accepted_students.count()
    in_progress_count = started_students.count()
    completed_count = completed_students.count()

    # Search
    search = request.GET.get('search', '').strip()

    if search:
        name_filter = (
            Q(student__full_name__icontains=search)
        )

        accepted_students = accepted_students.filter(name_filter)
        started_students = started_students.filter(name_filter)
        completed_students = completed_students.filter(name_filter)

    # Grade filter
    grade_id = request.GET.get('grade')

    if grade_id:
        accepted_students = accepted_students.filter(
            tutor_teaching__grade_subject__grade_id=grade_id
        )

        started_students = started_students.filter(
            tutor_teaching__grade_subject__grade_id=grade_id
        )

        completed_students = completed_students.filter(
            tutor_teaching__grade_subject__grade_id=grade_id
        )

    # Counts after search and before pagination
    search_not_started_count = accepted_students.count()
    search_in_progress_count = started_students.count()
    search_completed_count = completed_students.count()

    # Separate pagination for each table
    accepted_paginator = Paginator(accepted_students, 5)
    started_paginator = Paginator(started_students, 5)

    tab = request.GET.get('tab', 'not_started')
    page_number = request.GET.get('page', 1)

    # Default page objects
    page_obj_accepted = accepted_paginator.get_page(1)
    page_obj_started = started_paginator.get_page(1)

    if tab == 'not_started':
        page_obj_accepted = accepted_paginator.get_page(page_number)

    elif tab == 'in_progress':
        page_obj_started = started_paginator.get_page(page_number)

    context = {
        'accepted_students': page_obj_accepted,
        'started_students': page_obj_started,
        'completed_students': completed_students,
        'grades': Grade.objects.all(),

        'not_started_count': not_started_count,
        'in_progress_count': in_progress_count,
        'completed_count': completed_count,

        'search_not_started_count': search_not_started_count,
        'search_in_progress_count': search_in_progress_count,
        'search_completed_count': search_completed_count,        
    }

    # AJAX request
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':

        if tab == 'not_started':
            template = (
                'tutors/teaching_management/_not_started_table.html'
            )

        elif tab == 'in_progress':
            template = (
                'tutors/teaching_management/_in_progress_table.html'
            )

        else:
            return JsonResponse({
                'success': False,
                'message': 'Invalid tab requested.'
            }, status=400)

        html = render_to_string(
            template,
            context,
            request=request
        )

        return JsonResponse({
            'success': True,
            'html': html,
            'not_started_count': not_started_count,
            'in_progress_count': in_progress_count,
            'completed_count': completed_count,
            'search_not_started_count': search_not_started_count,
            'search_in_progress_count': search_in_progress_count,
            'search_completed_count': search_completed_count,
        })
    
    # Normal page request
    return render(
        request,
        'tutors/teaching_management/accepted-request.html',
        context
    )


@login_required
def rejected_student_request(request):
    tutor = request.user.tutor_profile

    rejected_requests = TutorRequest.objects.filter(
        tutor_teaching__tutor=tutor,
        status='rejected'
    ).select_related(
        'student',
        'tutor_teaching__grade_subject__grade',
        'tutor_teaching__grade_subject__subject'
    )

    paginator = Paginator(rejected_requests, 5)
    page_obj = paginator.get_page(request.GET.get('page'))

    context = {
        'rejected_requests': page_obj
    }

    return render(
        request,
        'tutors/teaching_management/rejected-request.html',
        context
    )


@login_required
def my_students(request):
    tutor = request.user.tutor_profile
    # Active requests belonging to this tutor
    active_requests = TutorRequest.objects.filter(
        tutor_teaching__tutor=tutor,
        status='in_progress'
    ).select_related(
        'tutor_teaching',
        'tutor_teaching__grade_subject',
        'tutor_teaching__grade_subject__grade',
        'tutor_teaching__grade_subject__subject'
    )

    # Get each student only once
    students = StudentProfile.objects.filter(
        tutor_requests__in=active_requests
    ).select_related(
        'user',
        'grade',
        'location'
    ).prefetch_related(
        Prefetch(
            'tutor_requests',
            queryset=active_requests,
            to_attr='active_tutor_requests'
        )
    ).distinct()

    # Search by student name
    search = request.GET.get('search', '').strip()

    if search:
        students = students.filter(
            Q(full_name__icontains=search) |
            Q(user__username__icontains=search)
        )

    # Filter by grade
    grade_id = request.GET.get('grade')

    if grade_id:
        students = students.filter(
            tutor_requests__in=active_requests,
            tutor_requests__tutor_teaching__grade_subject__grade_id=grade_id
        ).distinct()

    paginator = Paginator(students, 5)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    context = {
        'students': page_obj,
        'grades': Grade.objects.all(),
    }

    return render(
        request,
        'tutors/teaching_management/my-students.html',
        context
    )

@login_required
def completed_sessions(request):
    tutor = request.user.tutor_profile

    completed_requests = TutorRequest.objects.filter(
        tutor_teaching__tutor=tutor,
        status='completed'
    ).select_related(
        'student',
        'tutor_teaching__grade_subject__grade',
        'tutor_teaching__grade_subject__subject'
    )

    search = request.GET.get('search', '').strip()
    grade_id = request.GET.get('grade')

    if search:
        completed_requests = completed_requests.filter(
            student__full_name__icontains=search
        )

    if grade_id:
        completed_requests = completed_requests.filter(
            tutor_teaching__grade_subject__grade_id=grade_id
        )

    completed_requests = completed_requests.order_by(
        '-teaching_completed_at'
    )
    paginator = Paginator(completed_requests, 5)
    page_number = request.GET.get("page")
    page_obj = paginator.get_page(page_number)

    context = {
        'completed_requests': page_obj,
        'total_completed': completed_requests.count(),
        'grades': Grade.objects.all(),
    }

    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return render(
            request,
            'tutors/teaching_management/partials/completed-session-results.html',
            context
        )

    return render(
        request,
        'tutors/teaching_management/completed-sessions.html',
        context
    )

@login_required
def in_progress_details(request, req_id):
    student_request = get_object_or_404(
        TutorRequest.objects.select_related(
            'student',
            'student__user',
            'tutor_teaching',
            'tutor_teaching__grade_subject',
            'tutor_teaching__grade_subject__grade',
            'tutor_teaching__grade_subject__subject'
        ),
        id=req_id,
        tutor_teaching__tutor=request.user.tutor_profile,
        status='in_progress'
    )

    context = {
        'student_request': student_request,
    }

    return render(
        request,
        'tutors/teaching_management/student-details.html',
        context
    )

@login_required
def student_details(request, student_id):

    tutor = request.user.tutor_profile

    student = get_object_or_404(
        StudentProfile.objects.filter(
            id=student_id,
            tutor_requests__tutor_teaching__tutor=tutor,
            tutor_requests__status='in_progress'
        ).distinct().select_related(
            'user',
            'grade',
            'location'
        ).prefetch_related(
            Prefetch(
                'tutor_requests',
                queryset=TutorRequest.objects.filter(
                    tutor_teaching__tutor=tutor,
                    status='in_progress'
                ).select_related(
                    'tutor_teaching',
                    'tutor_teaching__grade_subject',
                    'tutor_teaching__grade_subject__grade',
                    'tutor_teaching__grade_subject__subject'
                ),
                to_attr='active_tutor_requests'
            )
        )
    )

    context = {
        'student': student,
        'active_requests': student.active_tutor_requests,
    }

    return render(
        request,
        'tutors/teaching_management/student-details.html',
        context
    )

@login_required
@require_POST
def start_teaching(request, start_request_id):

    tutor = request.user.tutor_profile

    student_request = get_object_or_404(
        TutorRequest,
        id=start_request_id,
        tutor_teaching__tutor=tutor,
        status='accepted'
    )

    student_request.status = 'in_progress'
    student_request.teaching_started_at = timezone.now()
    student_request.save()

    return JsonResponse({
        'success': True,
        'message': 'Teaching started successfully!'
    })

# @login_required
# @require_POST
# def complete_teaching(request, complete_request_id):

#     tutor = request.user.tutor_profile

#     teaching_request = get_object_or_404(
#         TutorRequest,
#         id=complete_request_id,
#         tutor_teaching__tutor=tutor,
#         status='in_progress'
#     )

#     teaching_request.status = 'completed'
#     teaching_request.teaching_completed_at = timezone.now()
#     teaching_request.save(
#         update_fields=['status', 'teaching_completed_at']
#     )

#     messages.success(
#         request,
#         'Teaching completed successfully!'
#     )

#     return redirect('accepted_request')

@login_required
@require_POST
def complete_teaching(request, complete_request_id):

    tutor = request.user.tutor_profile

    teaching_request = get_object_or_404(
        TutorRequest,
        id=complete_request_id,
        tutor_teaching__tutor=tutor,
        status='in_progress'
    )

    teaching_request.status = 'completed'
    teaching_request.teaching_completed_at = timezone.now()

    teaching_request.save(
        update_fields=['status', 'teaching_completed_at']
    )

    # Notifying student for course completion
    # notification part starts
    # completed
    tutor_name = request.user.tutor_profile.full_name
    if teaching_request.status == "completed":
        
        create_notification(
            recipient=teaching_request.student.user,
            sender=request.user,
            notification_type='course_completed',
            title='Course Completed',
            message=f"Mr. {tutor_name} has completed teaching you {teaching_request.tutor_teaching.grade_subject.grade} - {teaching_request.tutor_teaching.grade_subject.subject}.",
            link=reverse("tutor_requests"),
        )   
    # notification part ends


    return JsonResponse({
        'success': True,
        'message': 'Teaching marked as completed successfully!',
        'request_id': teaching_request.id
    })



@login_required
def my_tutor_profile(request):
    tutor = request.user.tutor_profile
    if request.method=="POST":
        data = {
            "full_name": request.POST.get("full_name", "").strip(),
            "gender": request.POST.get("gender", "").strip(),
            "phone": request.POST.get("phone", "").strip(),
            "description": request.POST.get("description", "").strip(),
            "experience": request.POST.get("experience", "").strip(),
            "region": request.POST.get("region", "").strip(),
            "district": request.POST.get("district", "").strip(),
            "city": request.POST.get("city", "").strip(),
            "address": request.POST.get("address", "").strip(),
            "highest_qualification": request.POST.get("highest_qualification", "").strip(),
            "study_field": request.POST.get("study_field", "").strip(),
            "degree_name": request.POST.get("degree_name", "").strip(),
            "college_name": request.POST.get("college_name", "").strip(),
            "university": request.POST.get("university", "").strip(),
            "country": request.POST.get("study_country", "").strip(),
            "gpa": request.POST.get("tutor_gpa", "").strip(),
        }
        # Check if any required field is empty
        missing_fields = [
            field.replace("_", " ").title()
            for field, value in data.items()
            if not value
        ]

        # Also check profile picture, certificate, and cv if the student doesn't have one saved yet
        if not tutor.profile_picture and "profile_picture" not in request.FILES:
            missing_fields.append("Profile Picture")

        if not tutor.certificate and "certificate" not in request.FILES:
            missing_fields.append("Certificate")

        if not tutor.cv and "cv" not in request.FILES:
            missing_fields.append("CV")

        if missing_fields:
            messages.error(
                request,
                f"Please fill in all required fields: {', '.join(missing_fields)}."
            )
            return render(
                request,
                "tutors/my-profile/my-profile.html",
                {
                    "tutor": tutor,
                    "regions": Region.objects.all()
                }
            )

        # Personal
        tutor.full_name = data["full_name"]
        tutor.gender = data["gender"]
        tutor.phone = data["phone"]
        if "profile_picture" in request.FILES:
            tutor.profile_picture = request.FILES["profile_picture"]

        # Location
        latitude = request.POST.get("latitude") or None
        longitude = request.POST.get("longitude") or None

        if tutor.location:
            location = tutor.location
            location.region_id = data["region"]
            location.district_id = data["district"]
            location.city_id = data["city"]
            location.address = data["address"]
            location.latitude = latitude
            location.longitude = longitude
            location.save()
        else:
            location = Location.objects.create(
                region_id=data["region"],
                district_id=data["district"],
                city_id=data["city"],
                address=data["address"],
                latitude=latitude,
                longitude=longitude,
            )
            tutor.location = location

        # About, Qualification & Academic
        tutor.description = data["description"]
        tutor.experience = data["experience"]
               
        # Qualification
        Qualification.objects.update_or_create(
            tutor=tutor,
            defaults={
                "highest_qualification": data["highest_qualification"],
                "study_field": data["study_field"],
                "degree_name": data["degree_name"],
                "college": data["college_name"],
                "university": data["university"],
                "country": data["country"],
                "gpa": data["gpa"] or None,
            },
        )    
    
        # Certification
        
        if "certificate" in request.FILES:
            tutor.certificate = request.FILES["certificate"]           
        
        # CV and FINAL
        
        if "cv" in request.FILES:
            tutor.cv = request.FILES["cv"]
        
        # Check whether this is the first completion
        first_completion = not tutor.profile_completed
        tutor.profile_completed = True
        tutor.save()
        # Notify admins when rejected tutor complete profile
        if first_completion:
            if(tutor.verification_status==0 | tutor.verification_status==2):
                notify_admins(
                    title="Rejected Tutor Profile Completed",
                    message=f"{tutor.full_name} has updated their tutor profile. Please review it.",
                    notification_type="profile_completed",
                    sender=request.user,
                    link=reverse("tutors_approval") 
                )


        messages.success(request, "Profile updated successfully!")
        return redirect(request.path)
    
    regions=Region.objects.all();
    return render(
        request,
        "tutors/my-profile/my-profile.html",
        {
            "tutor": tutor,
            "regions": regions,
        }
    )
