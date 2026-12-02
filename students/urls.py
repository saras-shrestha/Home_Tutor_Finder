from django.urls import path
from students import views
from django.contrib.auth import views as auth_views
from django.conf import settings
from django.conf.urls.static import static


urlpatterns = [
    path('student-dashboard/', views.student_dashboard, name='student_dashboard'),
    path('student-profile/', views.student_profile, name='student_profile'),

    # tutor management
    path('find-tutors/', views.find_tutors, name='find_tutors'),
    path('send-tutor-request/', views.send_tutor_request, name='send_tutor_request'),
    path('tutor-requests/', views.tutor_requests, name='tutor_requests'),

    path('get-districts/<int:region_id>/', views.get_districts, name='get_districts'),
    path('get-cities/<int:district_id>/', views.get_cities, name='get_cities'),

    # map
    path('address-autocomplete/', views.address_autocomplete, name='address_autocomplete'),
    path('save-location/', views.save_location, name='save_location'),
    
    # my_learnings
    path('my-tutors/', views.my_tutors, name='my_tutors'),
    path('my-tutor/<int:id>/details/', views.my_tutor_details, name='my_tutor_details'),
    path('my-reviews/', views.my_reviews, name='my_reviews'),
    

    # my_profile
    path('my-student-profile/', views.my_student_profile, name='my_student_profile'), 
       
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

