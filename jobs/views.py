# import django_filters
# from rest_framework import viewsets, permissions, status, filters
# from rest_framework.decorators import action
# from rest_framework.response import Response
# from django_filters.rest_framework import DjangoFilterBackend
# from .models import Job, Application, SavedJob
# from .serializers import JobSerializer, ApplicationSerializer
# from django.shortcuts import get_object_or_404
# from django.utils import timezone
# from django.db.models import Q
# from django.core.mail import send_mail

# class IsOwnerOrReadOnly(permissions.BasePermission):
#     def has_object_permission(self, request, view, obj):
#         if request.method in permissions.SAFE_METHODS:
#             return True
#         return obj.posted_by == request.user

# class JobFilter(django_filters.FilterSet):
#     location = django_filters.CharFilter(lookup_expr='icontains')
#     title = django_filters.CharFilter(lookup_expr='icontains')
#     company = django_filters.CharFilter(lookup_expr='icontains')
#     skills_required = django_filters.CharFilter(lookup_expr='icontains')

#     class Meta:
#         model = Job
#         fields = ['location', 'title', 'company', 'skills_required', 'is_active']

# class JobViewSet(viewsets.ModelViewSet):
#     queryset = Job.objects.filter(is_active=True).order_by('-created_at')
#     serializer_class = JobSerializer
#     filter_backends = [DjangoFilterBackend, filters.SearchFilter]
#     filterset_class = JobFilter
#     search_fields = ['title', 'company', 'location', 'skills_required', 'description']
#     permission_classes = [permissions.IsAuthenticatedOrReadOnly, IsOwnerOrReadOnly]

#     def get_permissions(self):
#         if self.action in ['list', 'retrieve']:
#             return [permissions.AllowAny()]
#         return [permissions.IsAuthenticated()]

#     def get_queryset(self):
#         qs = Job.objects.filter(is_active=True).order_by('-created_at')
#         # Hide expired jobs - but show all for my_jobs / my_applications
#         if self.action in ['my_jobs', 'my_applications', 'job_applications', 'saved']:
#             return Job.objects.all().order_by('-created_at')
#         qs = qs.filter(Q(deadline__isnull=True) | Q(deadline__gte=timezone.now().date()))
#         return qs

#     def perform_create(self, serializer):
#         if self.request.user.user_type.lower() != 'recruiter':
#             from rest_framework.exceptions import PermissionDenied
#             raise PermissionDenied("Only Recruiter can post jobs")
#         serializer.save(posted_by=self.request.user)

#     # ✅ FIXED - Was indented inside perform_create before, now at correct level
#     @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
#     def apply(self, request, pk=None):
#         job = self.get_object()
#         if request.user.user_type.lower() != 'seeker':
#             return Response({"error": "Only Job Seekers can apply"}, status=status.HTTP_403_FORBIDDEN)
#         if Application.objects.filter(job=job, applicant=request.user).exists():
#             return Response({"error": "You already applied to this job"}, status=status.HTTP_400_BAD_REQUEST)

#         app = Application.objects.create(
#             job=job,
#             applicant=request.user,
#             resume=request.FILES.get('resume'),
#             cover_letter=request.data.get('cover_letter', '')
#         )

#         # Email to RECRUITER
#         try:
#             send_mail(
#                 subject=f'New Application for {job.title} at {job.company}',
#                 message=f'''Hi {job.posted_by.full_name},

# You have a new application!

# --- JOB DETAILS ---
# Job Title: {job.title}
# Company: {job.company}
# Location: {job.location}
# Salary: Rs.{job.salary}
# Skills: {job.skills_required}
# Deadline: {job.deadline}
# Job ID: {job.id}

# --- APPLICANT DETAILS ---
# Name: {request.user.full_name}
# Email: {request.user.email}
# Cover Letter: {app.cover_letter or 'No cover letter'}
# Applied At: {app.applied_at.strftime('%d %b %Y, %I:%M %p')}

# Login to view: http://localhost:5173/jobs/{job.id}/applications/
# ''',
#                 from_email='noreply@jobportal.com',
#                 recipient_list=[job.posted_by.email],
#                 fail_silently=True,
#             )
#             # Confirmation to APPLICANT
#             send_mail(
#                 subject=f'Applied Successfully - {job.title} at {job.company}',
#                 message=f'''Hi {request.user.full_name},

# You successfully applied for:
# Job: {job.title}
# Company: {job.company}
# Location: {job.location}
# Salary: Rs.{job.salary}

# Recruiter will review and update status. Track in My Applications.
# ''',
#                 from_email='noreply@jobportal.com',
#                 recipient_list=[request.user.email],
#                 fail_silently=True,
#             )
#         except Exception as e:
#             print(f"Email failed: {e}")

#         return Response(ApplicationSerializer(app).data, status=status.HTTP_201_CREATED)

#     @action(detail=False, methods=['get'], permission_classes=[permissions.IsAuthenticated])
#     def my_jobs(self, request):
#         jobs = Job.objects.filter(posted_by=request.user).order_by('-created_at')
#         return Response(JobSerializer(jobs, many=True).data)

#     @action(detail=False, methods=['get'], permission_classes=[permissions.IsAuthenticated])
#     def my_applications(self, request):
#         apps = Application.objects.filter(applicant=request.user).order_by('-applied_at')
#         return Response(ApplicationSerializer(apps, many=True).data)

#     @action(detail=True, methods=['get'], url_path='applications', permission_classes=[permissions.IsAuthenticated])
#     def job_applications(self, request, pk=None):
#         job = self.get_object()
#         if job.posted_by != request.user:
#             return Response({"detail": "Only the job poster can view applications."}, status=403)
#         apps = Application.objects.filter(job=job).order_by('-applied_at')
#         return Response(ApplicationSerializer(apps, many=True).data)

#     @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
#     def save(self, request, pk=None):
#         job = self.get_object()
#         saved, created = SavedJob.objects.get_or_create(user=request.user, job=job)
#         if not created:
#             saved.delete()
#             return Response({'saved': False})
#         return Response({'saved': True})

#     @action(detail=False, methods=['get'], permission_classes=[permissions.IsAuthenticated])
#     def saved(self, request):
#         jobs = Job.objects.filter(savedjob__user=request.user).order_by('-savedjob__saved_at')
#         return Response(JobSerializer(jobs, many=True).data)

#     @action(detail=False, methods=['patch'], url_path='update-status/(?P<app_id>[^/.]+)', permission_classes=[permissions.IsAuthenticated])
#     def update_status(self, request, app_id=None):
#         app = get_object_or_404(Application, id=app_id)
#         if app.job.posted_by != request.user:
#             return Response({"detail": "Not allowed"}, status=403)
#         new_status = request.data.get('status')
#         app.status = new_status
#         app.save()
#         send_mail(
#             f'Application Update: {app.job.title} - {new_status.upper()}',
#             f'Hi {app.applicant.full_name},\n\nYour application for {app.job.title} at {app.job.company} is now: {new_status}.\n\nCheck My Applications page.',
#             'noreply@jobportal.com',
#             [app.applicant.email],
#             fail_silently=True,
#         )
#         return Response(ApplicationSerializer(app).data)

import django_filters
import threading  # ✅ 1. ADD THIS
from rest_framework import viewsets, permissions, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from .models import Job, Application, SavedJob
from .serializers import JobSerializer, ApplicationSerializer
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.db.models import Q
from django.core.mail import send_mail

# ✅ 2. ADD THIS HELPER - Right here, outside class
def send_email_async(subject, message, recipient):
    """Send email in background thread - Apply returns instantly, no lag"""
    def _send():
        try:
            send_mail(subject, message, 'noreply@jobportal.com', [recipient], fail_silently=True)
        except Exception as e:
            print(f"Email failed to {recipient}: {e}")
    threading.Thread(target=_send, daemon=True).start()

class IsOwnerOrReadOnly(permissions.BasePermission):
    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        return obj.posted_by == request.user

class JobFilter(django_filters.FilterSet):
    location = django_filters.CharFilter(lookup_expr='icontains')
    title = django_filters.CharFilter(lookup_expr='icontains')
    company = django_filters.CharFilter(lookup_expr='icontains')
    skills_required = django_filters.CharFilter(lookup_expr='icontains')

    class Meta:
        model = Job
        fields = ['location', 'title', 'company', 'skills_required', 'is_active']

class JobViewSet(viewsets.ModelViewSet):
    queryset = Job.objects.filter(is_active=True).order_by('-created_at')
    serializer_class = JobSerializer
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_class = JobFilter
    search_fields = ['title', 'company', 'location', 'skills_required', 'description']
    permission_classes = [permissions.IsAuthenticatedOrReadOnly, IsOwnerOrReadOnly]

    def get_permissions(self):
        if self.action in ['list', 'retrieve']:
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        qs = Job.objects.filter(is_active=True).order_by('-created_at')
        if self.action in ['my_jobs', 'my_applications', 'job_applications', 'saved']:
            return Job.objects.all().order_by('-created_at')
        qs = qs.filter(Q(deadline__isnull=True) | Q(deadline__gte=timezone.now().date()))
        return qs

    def perform_create(self, serializer):
        if self.request.user.user_type.lower() != 'recruiter':
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("Only Recruiter can post jobs")
        serializer.save(posted_by=self.request.user)

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def apply(self, request, pk=None):
        job = self.get_object()
        if request.user.user_type.lower() != 'seeker':
            return Response({"error": "Only Job Seekers can apply"}, status=status.HTTP_403_FORBIDDEN)
        if Application.objects.filter(job=job, applicant=request.user).exists():
            return Response({"error": "You already applied to this job"}, status=status.HTTP_400_BAD_REQUEST)

        app = Application.objects.create(
            job=job,
            applicant=request.user,
            resume=request.FILES.get('resume'),
            cover_letter=request.data.get('cover_letter', '')
        )

        # ✅ 3. CHANGED - No more blocking send_mail, now async - Instant return
        send_email_async(
            f'New Application for {job.title} at {job.company}',
            f'''Hi {job.posted_by.full_name},

You have a new application!

--- JOB DETAILS ---
Job Title: {job.title}
Company: {job.company}
Location: {job.location}
Salary: Rs.{job.salary}
Skills: {job.skills_required}
Deadline: {job.deadline}
Job ID: {job.id}

--- APPLICANT DETAILS ---
Name: {request.user.full_name}
Email: {request.user.email}
Cover Letter: {app.cover_letter or 'No cover letter'}
Applied At: {app.applied_at.strftime('%d %b %Y, %I:%M %p')}

Login to view: http://localhost:5173/jobs/{job.id}/applications/
''',
            job.posted_by.email
        )

        # ✅ 3. CHANGED - Jobseeker email - Now with FULL job details
        send_email_async(
            f'Applied Successfully - {job.title} at {job.company}',
            f'''Hi {request.user.full_name},

You successfully applied for this job! ✅

--- JOB DETAILS ---
Job Title: {job.title}
Company: {job.company}
Location: {job.location}
Salary: Rs.{job.salary}
Skills Required: {job.skills_required}
Deadline: {job.deadline}
Status: Applied (Waiting for recruiter review)

--- YOUR APPLICATION ---
Cover Letter: {app.cover_letter or 'No cover letter'}
Applied At: {app.applied_at.strftime('%d %b %Y, %I:%M %p')}

Recruiter will review and update status to Shortlisted / Hired / Rejected.
Track it here: http://localhost:5173/my-applications/

Good Luck!
JobPortal Team
''',
            request.user.email
        )

        return Response(ApplicationSerializer(app).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=['get'], permission_classes=[permissions.IsAuthenticated])
    def my_jobs(self, request):
        jobs = Job.objects.filter(posted_by=request.user).order_by('-created_at')
        return Response(JobSerializer(jobs, many=True).data)

    @action(detail=False, methods=['get'], permission_classes=[permissions.IsAuthenticated])
    def my_applications(self, request):
        apps = Application.objects.filter(applicant=request.user).order_by('-applied_at')
        return Response(ApplicationSerializer(apps, many=True).data)

    @action(detail=True, methods=['get'], url_path='applications', permission_classes=[permissions.IsAuthenticated])
    def job_applications(self, request, pk=None):
        job = self.get_object()
        if job.posted_by != request.user:
            return Response({"detail": "Only the job poster can view applications."}, status=403)
        apps = Application.objects.filter(job=job).order_by('-applied_at')
        return Response(ApplicationSerializer(apps, many=True).data)

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def save(self, request, pk=None):
        job = self.get_object()
        saved, created = SavedJob.objects.get_or_create(user=request.user, job=job)
        if not created:
            saved.delete()
            return Response({'saved': False})
        return Response({'saved': True})

    @action(detail=False, methods=['get'], permission_classes=[permissions.IsAuthenticated])
    def saved(self, request):
        jobs = Job.objects.filter(savedjob__user=request.user).order_by('-savedjob__saved_at')
        return Response(JobSerializer(jobs, many=True).data)

    @action(detail=False, methods=['patch'], url_path='update-status/(?P<app_id>[^/.]+)', permission_classes=[permissions.IsAuthenticated])
    def update_status(self, request, app_id=None):
        app = get_object_or_404(Application, id=app_id)
        if app.job.posted_by != request.user:
            return Response({"detail": "Not allowed"}, status=403)
        new_status = request.data.get('status')
        app.status = new_status
        app.save()
        # ✅ 3. CHANGED - Also async, so Shortlist/Hire also instant
        send_email_async(
            f'Application Update: {app.job.title} - {new_status.upper()}',
            f'Hi {app.applicant.full_name},\n\nYour application for {app.job.title} at {app.job.company} is now: {new_status}.\n\nCheck My Applications page.',
            app.applicant.email
        )
        return Response(ApplicationSerializer(app).data)