# from rest_framework import viewsets, permissions, status, filters
# from rest_framework.decorators import action
# from rest_framework.response import Response
# from .models import Job, Application
# from .serializers import JobSerializer, ApplicationSerializer


# class IsOwnerOrReadOnly(permissions.BasePermission):
#     def has_object_permission(self, request, view, obj):
#         # Anyone can READ
#         if request.method in permissions.SAFE_METHODS:
#             return True
#         # Only owner can EDIT / DELETE
#         return obj.posted_by == request.user

# class JobViewSet(viewsets.ModelViewSet):
#     queryset = Job.objects.filter(is_active=True).order_by('-created_at')
#     serializer_class = JobSerializer
#     filter_backends = [filters.SearchFilter]
#     search_fields = ['title', 'company', 'location', 'skills_required', 'description']
#     permission_classes = [permissions.IsAuthenticatedOrReadOnly, IsOwnerOrReadOnly]

#     def get_permissions(self):
#         # Anyone can see jobs, only logged-in can post/apply
#         if self.action in ['list', 'retrieve']:
#             return [permissions.AllowAny()]
#         return [permissions.IsAuthenticated()]

#     def perform_create(self, serializer):
#         # Only recruiter can post job
#         if self.request.user.user_type != 'recruiter':
#             from rest_framework.exceptions import PermissionDenied
#             raise PermissionDenied("Only Recruiter can post jobs")
#         serializer.save(posted_by=self.request.user)

#     @action(detail=True, methods=['post'], permission_classes=[permissions.IsAuthenticated])
#     def apply(self, request, pk=None):
#         job = self.get_object()
#         # Only seeker can apply
#         if request.user.user_type != 'seeker':
#             return Response({"error": "Only Job Seekers can apply"}, status=status.HTTP_403_FORBIDDEN)
#         # Already applied?
#         if Application.objects.filter(job=job, applicant=request.user).exists():
#             return Response({"error": "You already applied to this job"}, status=status.HTTP_400_BAD_REQUEST)

#         app = Application.objects.create(
#             job=job,
#             applicant=request.user,
#             resume=request.data.get('resume', ''),
#             cover_letter=request.data.get('cover_letter', '')
#         )
#         return Response(ApplicationSerializer(app).data, status=status.HTTP_201_CREATED)

#     @action(detail=False, methods=['get'], permission_classes=[permissions.IsAuthenticated])
#     def my_jobs(self, request):
#         # Recruiter: jobs I posted
#         jobs = Job.objects.filter(posted_by=request.user).order_by('-created_at')
#         return Response(JobSerializer(jobs, many=True).data)

#     @action(detail=False, methods=['get'], permission_classes=[permissions.IsAuthenticated])
#     def my_applications(self, request):
#         # Seeker: jobs I applied to
#         apps = Application.objects.filter(applicant=request.user).order_by('-applied_at')
#         return Response(ApplicationSerializer(apps, many=True).data)

#     @action(detail=True, methods=['get'], url_path='applications', permission_classes=[permissions.IsAuthenticated])
#     def job_applications(self, request, pk=None):
#         job = self.get_object()
        
#         # Only the employer who posted this job can see applicants
#         if job.posted_by != request.user:
#             return Response(
#                 {"detail": "Only the job poster can view applications."},
#                 status=403
#             )
        
#         apps = Application.objects.filter(job=job).order_by('-applied_at')
#         return Response(ApplicationSerializer(apps, many=True).data)

import django_filters
from rest_framework import viewsets, permissions, status, filters
from rest_framework.decorators import action
from rest_framework.response import Response
from django_filters.rest_framework import DjangoFilterBackend
from .models import Job, Application
from .serializers import JobSerializer, ApplicationSerializer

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
            resume=request.data.get('resume', ''),
            cover_letter=request.data.get('cover_letter', '')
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