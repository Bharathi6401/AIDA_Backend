from rest_framework import serializers
# from .models import Data

# class DataSerializer(serializers.ModelSerializer):
#     machine_name = serializers.CharField(source='machine.machine_name', read_only=True)
#     device_name = serializers.CharField(source='actual_device_name.actual_device_name', read_only=True)
#     parameter_name = serializers.CharField(source='parameter.parameter_name', read_only=True)

#     class Meta:
#         model = Data
#         fields = ['data_id', 'machine', 'machine_name', 'actual_device_name', 'device_name',
#                   'parameter', 'parameter_name', 'value', 'reading_time']

