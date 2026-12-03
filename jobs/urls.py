# from django.urls import path, include
# from rest_framework.routers import DefaultRouter
# from .views import JobViewSet

# router = DefaultRouter()
# router.register(r'', JobViewSet, basename='job')

# urlpatterns = [
#     path('', include(router.urls)),
# ]

from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import JobViewSet

router = DefaultRouter()
router.register(r'', JobViewSet, basename='job')

urlpatterns = [
    # MUST BE BEFORE router.urls - otherwise 'my-applications'
    # is treated as a Job ID (pk)
    path('my-applications/', JobViewSet.as_view({'get': 'my_applications'}), name='my-applications'),
    path('my-jobs/', JobViewSet.as_view({'get': 'my_jobs'}), name='my-jobs'),
    path('<int:pk>/apply/', JobViewSet.as_view({'post': 'apply'}), name='job-apply'),
    path('<int:pk>/applications/', JobViewSet.as_view({'get': 'job_applications'}), name='job-applications'),
    path('', include(router.urls)),
]