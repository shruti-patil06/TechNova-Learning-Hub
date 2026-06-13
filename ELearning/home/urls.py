from django.urls import path
from . import views

urlpatterns = [
    path('', views.home_page, name='home'),

    # student
    path('landing/', views.landing_page, name='landing'),
    path('login/', views.login_page, name='login'),
    path('signup/', views.signup_page, name='signup'),

    # admin
    path('admin_landing/', views.admin_landing, name='admin_landing'),
    path('admin_login/', views.admin_login, name='admin_login'),
    path('admin_signup/', views.admin_signup, name='admin_signup'),

    # profile
    path('profile/', views.complete_profile, name='profile'),
    path('auth/redirect/', views.post_login_redirect, name='post_login_redirect'),

    # dashboards
    path('dashboard/', views.dashboard, name='dashboard'),
    path('my-courses/', views.my_courses_page, name='my_courses'),
    path('certificate/', views.certificate_page, name='certificate_page'),
    path('student-profile/', views.student_profile_page, name='student_profile'),
    path('admin-dashboard/', views.admin_dashboard, name='admin_dashboard'),

    # upload
    path('upload-course/', views.upload_course, name='upload_course'),
    path('add-videos/<int:course_id>/', views.add_videos, name='add_videos'),

    # update/delete course
    path('update-course/<int:course_id>/', views.update_course, name='update_course'),
    path('delete-course/<int:course_id>/', views.delete_course, name='delete_course'),

    # payment
    path('buy-course/<int:course_id>/', views.buy_course, name='buy_course'),
    path('payment-success/', views.payment_success, name='payment_success'),

    path('view-course/<int:course_id>/', views.view_course, name='view_course'),

    path('mark-video-complete/<int:video_id>/', views.mark_video_complete, name='mark_video_complete'),
    path('take-assessment/<int:course_id>/', views.take_assessment, name='take_assessment'),
    path('certificate/<int:course_id>/', views.certificate, name='certificate'),
]