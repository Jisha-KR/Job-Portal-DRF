import django_filters
from rest_framework import viewsets, permissions, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from .models import Job, Application,SavedJob
from .serializers import JobSerializer, ApplicationSerializer
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.db.models import Q


class IsOwnerOrReadOnly(permissions.BasePermission):
    def has_object_permission(self, request, view, obj):
        # Anyone can READ
        if request.method in permissions.SAFE_METHODS:
            return True
        # Only owner can EDIT / DELETE
        return obj.posted_by == request.user

# NEW: This makes ?location=banglore work like search - case-insensitive, partial match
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
    # CHANGED: Added DjangoFilterBackend
    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_class = JobFilter  # CHANGED: Added this
    search_fields = ['title', 'company', 'location', 'skills_required', 'description']
    permission_classes = [permissions.IsAuthenticatedOrReadOnly, IsOwnerOrReadOnly]

    def get_permissions(self):
        # Anyone can see jobs, only logged-in can post/apply
        if self.action in ['list', 'retrieve']:
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]

    def perform_create(self, serializer):
        # Only recruiter can post job
        if self.request.user.user_type != 'recruiter':
            from rest_framework.exceptions import PermissionDenied
            raise PermissionDenied("Only Recruiter can post jobs")
        serializer.save(posted_by=self.request.user)

        @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
        def apply(self, request, pk=None):
            job = self.get_object()
            # Only seeker can apply
            if request.user.user_type != 'seeker':
                return Response({"error": "Only Job Seekers can apply"}, status=status.HTTP_403_FORBIDDEN)
            # Already applied?
            if Application.objects.filter(job=job, applicant=request.user).exists():
                return Response({"error": "You already applied to this job"}, status=status.HTTP_400_BAD_REQUEST)

            app = Application.objects.create(
                job=job,
                applicant=request.user,
                resume=request.FILES.get('resume'),
                cover_letter=request.data.get('cover_letter', '')
            )

            # ✅ NEW - Email to RECRUITER when someone applies
            from django.core.mail import send_mail
            send_mail(
                subject=f'🔔 New Application for {job.title} at {job.company}',
                message=f'''Hi {job.posted_by.full_name},

    You have a new application for your job!

    --- JOB DETAILS ---
    Job Title: {job.title}
    Company: {job.company}
    Location: {job.location}
    Salary: ₹{job.salary}
    Skills: {job.skills_required}
    Deadline: {job.deadline}
    Job ID: {job.id}

    --- APPLICANT DETAILS ---
    Name: {request.user.full_name}
    Email: {request.user.email}
    Cover Letter: {app.cover_letter or 'No cover letter'}
    Applied At: {app.applied_at.strftime('%d %b %Y, %I:%M %p')}

    Resume: Attached in portal - Login to download

    Login to view all applicants:
    http://localhost:5173/jobs/{job.id}/applications/

    ---
    JobPortal Team
    ''',
                from_email='noreply@jobportal.com',
                recipient_list=[job.posted_by.email], # ✅ Recruiter email
                fail_silently=False, # ✅ Set False now to see errors in terminal
            )

            # ✅ OPTIONAL - Confirmation email to APPLICANT
            send_mail(
                subject=f'✅ Applied Successfully - {job.title} at {job.company}',
                message=f'''Hi {request.user.full_name},

    You successfully applied for:

    Job: {job.title}
    Company: {job.company}
    Location: {job.location}
    Salary: ₹{job.salary}

    Recruiter will review your application and update status.
    You can track it in My Applications page.

    Good Luck!
    JobPortal Team
    ''',
                from_email='noreply@jobportal.com',
                recipient_list=[request.user.email],
                fail_silently=True,
            )

            return Response(ApplicationSerializer(app).data, status=status.HTTP_201_CREATED)
        
    @action(detail=False, methods=['get'], permission_classes=[permissions.IsAuthenticated])
    def my_jobs(self, request):
        # Recruiter: jobs I posted
        jobs = Job.objects.filter(posted_by=request.user).order_by('-created_at')
        return Response(JobSerializer(jobs, many=True).data)

    @action(detail=False, methods=['get'], permission_classes=[permissions.IsAuthenticated])
    def my_applications(self, request):
        # Seeker: jobs I applied to
        apps = Application.objects.filter(applicant=request.user).order_by('-applied_at')
        return Response(ApplicationSerializer(apps, many=True).data)

    @action(detail=True, methods=['get'], url_path='applications', permission_classes=[permissions.IsAuthenticated])
    def job_applications(self, request, pk=None):
        job = self.get_object()
        
        # Only the employer who posted this job can see applicants
        if job.posted_by != request.user:
            return Response(
                {"detail": "Only the job poster can view applications."},
                status=403
            )
        
        apps = Application.objects.filter(job=job).order_by('-applied_at')
        return Response(ApplicationSerializer(apps, many=True).data)

    @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
    def save(self, request, pk=None):
        # ✅ SAVE / UNSAVE - Toggle
        job = self.get_object()
        saved, created = SavedJob.objects.get_or_create(user=request.user, job=job)
        if not created:
            saved.delete()
            return Response({'saved': False})
        return Response({'saved': True})

    @action(detail=False, methods=['get'], permission_classes=[permissions.IsAuthenticated])
    def saved(self, request):
        # ✅ SAVED JOBS LIST
        jobs = Job.objects.filter(savedjob__user=request.user).order_by('-savedjob__saved_at')
        return Response(JobSerializer(jobs, many=True).data)

    @action(detail=False, methods=['patch'], url_path='update-status/(?P<app_id>[^/.]+)', permission_classes=[permissions.IsAuthenticated])
    def update_status(self, request, app_id=None):
        # ✅ STATUS + EMAIL
        app = get_object_or_404(Application, id=app_id)
        # Only job poster can change
        if app.job.posted_by != request.user:
            return Response({"detail": "Not allowed"}, status=403)
        
        new_status = request.data.get('status')
        app.status = new_status
        app.save()

        # Email - will print in terminal if you use console backend
        from django.core.mail import send_mail
        send_mail(
            f'Application Update: {app.job.title} - {new_status.upper()}',
            f'Hi {app.applicant.full_name},\n\nYour application for {app.job.title} at {app.job.company} is now: {new_status}.\n\nCheck My Applications page.',
            'noreply@jobportal.com',
            [app.applicant.email],
            fail_silently=False,
        )
        return Response(ApplicationSerializer(app).data)

    def get_queryset(self):      
        qs = Job.objects.filter(is_active=True).order_by('-created_at')
        # Hide expired jobs
        qs = qs.filter(Q(deadline__isnull=True) | Q(deadline__gte=timezone.now().date()))
        return qs