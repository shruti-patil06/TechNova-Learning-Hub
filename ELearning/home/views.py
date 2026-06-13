from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages
from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login
from django.contrib.auth.decorators import login_required
from django.conf import settings
from home.models import Profile, Course, Purchase, Video, VideoProgress, Question, AssessmentResult
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.db.models import Count, Sum
import json
import razorpay
from django.http import JsonResponse
from .models import Course
from .emails import send_welcome_email

MODEL_AUTH_BACKEND = 'django.contrib.auth.backends.ModelBackend'


def login_user(request, user):
    """Log in with the default model backend (required when OAuth is enabled)."""
    login(request, user, backend=MODEL_AUTH_BACKEND)


# ================= ADMIN DASHBOARD =================
@login_required
def admin_dashboard(request):
    if not request.user.is_staff:
        return redirect('login')

    courses = Course.objects.filter(instructor=request.user).annotate(
        enrolled_students=Count("purchase", distinct=True)
    ).order_by("-created_at")
    course_ids = courses.values_list("id", flat=True)
    purchases = Purchase.objects.filter(course_id__in=course_ids)

    total_courses = courses.count()
    total_students = purchases.values("user_id").distinct().count()
    total_enrollments = purchases.count()
    total_revenue = purchases.aggregate(total=Sum("course__price"))["total"] or 0

    return render(request, 'admin_dashboard.html', {
        'courses': courses,
        'total_courses': total_courses,
        'total_students': total_students,
        'total_enrollments': total_enrollments,
        'total_revenue': total_revenue,
        'admin_name': request.user.first_name,
        'admin_email': request.user.email
    })


# ================= HOME PAGE =================
def home_page(request):
    return render(request, 'home.html')


# ================= STUDENT LANDING PAGE =================
def landing_page(request):
    popular_courses = Course.objects.filter(
        instructor__is_staff=True
    ).select_related("instructor").order_by("-created_at")[:6]

    return render(request, 'landing.html', {
        "popular_courses": popular_courses
    })


# ================= STUDENT SIGNUP =================
def signup_page(request):
    if request.method == "POST":
        name = request.POST.get("name")
        email = request.POST.get("email")
        password = request.POST.get("password")

        if User.objects.filter(username=email).exists():
            return render(request, "signup.html", {
                "error": "User already exists"
            })

        user = User.objects.create_user(
            username=email,
            email=email,
            password=password
        )

        user.first_name = name
        user.is_staff = False
        user.save()

        if not send_welcome_email(user):
            messages.warning(
                request,
                "Account created, but the welcome email could not be sent. "
                "Ask the site admin to configure email in ELearning/.env.",
            )
        login_user(request, user)
        return redirect("profile")

    return render(request, "signup.html")


# ================= STUDENT LOGIN =================
def login_page(request):
    if request.method == "POST":
        email = request.POST.get("email")
        password = request.POST.get("password")

        user = authenticate(request, username=email, password=password)

        if user is not None:
            if user.is_staff:
                return render(request, "login.html", {
                    "error": "Admins should login from admin login page"
                })

            login_user(request, user)
            if not Profile.objects.filter(user=user).exists():
                return redirect("profile")
            return redirect("dashboard")
        else:
            return render(request, "login.html", {
                "error": "Invalid email or password"
            })

    return render(request, "login.html")


# ================= ADMIN LANDING =================
def admin_landing(request):
    return render(request, "admin_landing.html")


# ================= ADMIN SIGNUP =================
def admin_signup(request):
    if request.method == "POST":
        name = request.POST.get("name")
        email = request.POST.get("email")
        password = request.POST.get("password")

        if User.objects.filter(username=email).exists():
            return render(request, "admin_signup.html", {
                "error": "Admin already exists"
            })

        user = User.objects.create_user(
            username=email,
            email=email,
            password=password
        )

        user.first_name = name
        user.is_staff = True
        user.save()

        login_user(request, user)
        return redirect("admin_dashboard")

    return render(request, "admin_signup.html")


# ================= ADMIN LOGIN =================
def admin_login(request):
    if request.method == "POST":
        email = request.POST.get("email")
        password = request.POST.get("password")

        user = authenticate(request, username=email, password=password)

        if user is not None:
            if not user.is_staff:
                return render(request, "admin_login.html", {
                    "error": "Only admins can login here"
                })

            login_user(request, user)
            return redirect("admin_dashboard")

        else:
            return render(request, "admin_login.html", {
                "error": "Invalid email/password"
            })

    return render(request, "admin_login.html")


# ================= POST-LOGIN REDIRECT =================
@login_required
def post_login_redirect(request):
    if request.user.is_staff:
        return redirect("admin_dashboard")
    if not Profile.objects.filter(user=request.user).exists():
        return redirect("profile")
    return redirect("dashboard")


# ================= COMPLETE PROFILE =================
@login_required
def complete_profile(request):
    profile = Profile.objects.filter(user=request.user).first()

    if request.method == "POST":
        age_raw = request.POST.get("age")
        try:
            age = int(age_raw)
        except (TypeError, ValueError):
            age = 18

        Profile.objects.update_or_create(
            user=request.user,
            defaults={
                "age": age,
                "education": request.POST.get("education", ""),
                "interest": request.POST.get("domain", ""),
                "level": request.POST.get("level", ""),
            }
        )
        messages.success(request, "Profile saved successfully.")
        return redirect("dashboard")

    return render(request, "complete_profile.html", {"profile": profile})


# ================= STUDENT DASHBOARD =================
@login_required
def dashboard(request):
    profile = Profile.objects.filter(user=request.user).first()
    purchases = Purchase.objects.filter(user=request.user).select_related("course").order_by("-purchased_at")
    purchased_course_ids = list(purchases.values_list("course_id", flat=True))

    enrolled_courses = []
    for purchase in purchases:
        c = purchase.course
        progress = calculate_progress(request.user, c)
        enrolled_courses.append({
            'course': c,
            'progress': progress,
            'purchased_at': purchase.purchased_at
        })

    available_courses = Course.objects.exclude(id__in=purchased_course_ids)

    passed_results = AssessmentResult.objects.filter(
        user=request.user,
        passed=True
    ).select_related("course").order_by("-id")

    # Keep one latest passed result per course to represent earned certificates.
    certificate_map = {}
    for result in passed_results:
        if result.course_id not in certificate_map:
            certificate_map[result.course_id] = result

    earned_certificates = list(certificate_map.values())

    return render(request, "dashboard.html", {
        "profile": profile,
        "enrolled_courses": enrolled_courses,
        "available_courses": available_courses,
        "earned_certificates": earned_certificates,
        "total_certificates": len(earned_certificates),
        "total_enrolled": len(enrolled_courses)
    })


# ================= STUDENT PAGES =================
@login_required
def my_courses_page(request):
    purchases = Purchase.objects.filter(user=request.user).select_related("course").order_by("-purchased_at")
    enrolled_courses = []
    for purchase in purchases:
        course = purchase.course
        enrolled_courses.append({
            "course": course,
            "progress": calculate_progress(request.user, course),
            "purchased_at": purchase.purchased_at
        })

    return render(request, "my_courses.html", {
        "enrolled_courses": enrolled_courses
    })


@login_required
def certificate_page(request):
    passed_results = AssessmentResult.objects.filter(
        user=request.user,
        passed=True
    ).select_related("course").order_by("-id")

    certificate_map = {}
    for result in passed_results:
        if result.course_id not in certificate_map:
            certificate_map[result.course_id] = result

    earned_certificates = list(certificate_map.values())

    return render(request, "certificate.html", {
        "earned_certificates": earned_certificates
    })


@login_required
def student_profile_page(request):
    profile = Profile.objects.filter(user=request.user).first()
    return render(request, "student-profile.html", {
        "profile": profile
    })


# ================= UPLOAD COURSE =================
@login_required
def upload_course(request):
    if request.method == "POST":
        course = Course.objects.create(
            instructor=request.user,
            title=request.POST.get('title'),
            description=request.POST.get('description'),
            price=float(request.POST.get('price')),
            thumbnail=request.FILES.get('thumbnail')
        )
        return redirect('add_videos', course_id=course.id)

    return render(request, 'admin_dashboard.html')


# ================= BUY COURSE (DEMO MODE) =================
@login_required
def buy_course(request, course_id):
    course = get_object_or_404(Course, id=course_id)
    return render(request, "payment.html", {"course": course})


# ================= PAYMENT SUCCESS (DEMO MODE) =================
@csrf_exempt
@login_required
def payment_success(request):
    if request.method == "POST":
        data = json.loads(request.body)
        course_id = data.get("course_id")
        payment_id = data.get("razorpay_payment_id", "demo_pay_id_123")

        try:
            course = Course.objects.get(id=course_id)
            Purchase.objects.get_or_create(
                user=request.user,
                course=course,
                defaults={"payment_id": payment_id}
            )
            return JsonResponse({"status": "success"})
        except Exception as e:
            return JsonResponse({"status": "failed", "error": str(e)})

    return JsonResponse({"status": "invalid"})


# ================= UPDATE COURSE =================
@login_required
def update_course(request, course_id):
    if not request.user.is_staff:
        return redirect('login')

    course = get_object_or_404(Course, id=course_id, instructor=request.user)

    if request.method == "POST":
        course.title = request.POST.get("title")
        course.description = request.POST.get("description")
        course.price = request.POST.get("price")

        if request.FILES.get("thumbnail"):
            course.thumbnail = request.FILES.get("thumbnail")

        course.save()
        return redirect("admin_dashboard")

    return render(request, "update_course.html", {"course": course})


# ================= DELETE COURSE =================
@login_required
def delete_course(request, course_id):
    if not request.user.is_staff:
        return redirect('login')

    course = get_object_or_404(Course, id=course_id, instructor=request.user)
    course.delete()

    return redirect("admin_dashboard")


# ================= VIEW COURSE =================
@login_required
def view_course(request, course_id):
    course = Course.objects.get(id=course_id)
    videos = course.videos.all()

    progress = calculate_progress(request.user, course)

    return render(request, 'view_course.html', {
        'course': course,
        'videos': videos,
        'progress': progress
    })


# ================= ADD VIDEOS =================
def add_videos(request, course_id):
    course = Course.objects.get(id=course_id)

    if request.method == "POST":
        # Save video if provided
        title = request.POST.get('title')
        video_file = request.FILES.get('video')
        
        if title and video_file:
            Video.objects.create(
                course=course,
                title=title,
                video_file=video_file
            )
            
        # Save assessment questions
        total_questions = int(request.POST.get('total_questions', 0))
        if total_questions >= 10:
            # delete old questions for this course if we are re-uploading
            course.questions.all().delete()
            
            for i in range(1, total_questions + 1):
                text = request.POST.get(f'q{i}_text')
                opt1 = request.POST.get(f'q{i}_opt1')
                opt2 = request.POST.get(f'q{i}_opt2')
                opt3 = request.POST.get(f'q{i}_opt3')
                opt4 = request.POST.get(f'q{i}_opt4')
                correct = request.POST.get(f'q{i}_correct')
                
                if text and opt1 and opt2 and opt3 and opt4 and correct:
                    Question.objects.create(
                        course=course,
                        text=text,
                        option1=opt1,
                        option2=opt2,
                        option3=opt3,
                        option4=opt4,
                        correct_option=correct
                    )
        
        messages.success(request, 'Successfully uploaded video and assessment questions.')
        return redirect('add_videos', course_id=course.id)

    return render(request, 'add_videos.html', {'course': course})


# ================= MARK VIDEO COMPLETE =================
def mark_video_complete(request, video_id):
    video = Video.objects.get(id=video_id)

    VideoProgress.objects.update_or_create(
        user=request.user,
        video=video,
        defaults={'completed': True}
    )

    return JsonResponse({'status': 'ok'})


# ================= TAKE ASSESSMENT =================
@login_required
def take_assessment(request, course_id):
    course = get_object_or_404(Course, id=course_id)
    progress = calculate_progress(request.user, course)

    if progress < 100:
        return render(request, 'take_assessment.html', {
            'course': course, 
            'error': 'Please complete the course to give the assessment.'
        })

    questions = course.questions.all()
    if not questions.exists():
        return render(request, 'take_assessment.html', {
            'course': course, 
            'error': 'No assessment questions available for this course.'
        })

    if request.method == 'POST':
        score = 0
        for q in questions:
            user_answer = request.POST.get(f'q_{q.id}')
            if user_answer == q.correct_option:
                score += 1
        
        passed = score >= 5
        
        AssessmentResult.objects.create(
            user=request.user,
            course=course,
            score=score,
            passed=passed
        )

        return render(request, 'take_assessment.html', {
            'course': course,
            'questions': questions,
            'score': score,
            'passed': passed,
            'total': questions.count(),
            'submitted': True
        })

    return render(request, 'take_assessment.html', {
        'course': course,
        'questions': questions,
        'submitted': False
    })

# ================= CERTIFICATE =================
@login_required
def certificate(request, course_id):
    course = get_object_or_404(Course, id=course_id)
    result = AssessmentResult.objects.filter(user=request.user, course=course, passed=True).last()
    
    if not result:
        return redirect('take_assessment', course_id=course.id)

    return render(request, 'course_certificate.html', {
        'course': course,
        'user': request.user,
        'date': result.id # Using ID as placeholder for date if needed, or we can use today's date
    })

# ================= CALCULATE PROGRESS =================
def calculate_progress(user, course):
    total = Video.objects.filter(course=course).count()

    completed = VideoProgress.objects.filter(
        user=user,
        video__course=course,
        completed=True
    ).count()

    if total == 0:
        return 0

    return int((completed / total) * 100)