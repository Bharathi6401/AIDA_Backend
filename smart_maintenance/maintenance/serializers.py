from rest_framework import serializers
from .models import *

# class DashboardDataSerializer(serializers.ModelSerializer):
#     class Meta:
#         model = DashboardData
#         fields = '__all__'




class CommonMstSerializer(serializers.ModelSerializer):
    class Meta:
        model = CommonMst
        fields = '__all__'


class BloodGroupSerializer(serializers.ModelSerializer):
    class Meta:
        model = BloodGroup
        fields = '__all__'