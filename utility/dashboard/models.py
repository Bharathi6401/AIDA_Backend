from django.db import models

# class Machine(models.Model):
#     machine_id = models.AutoField(primary_key=True)
#     machine_name = models.CharField(max_length=100)
#     location = models.CharField(max_length=100)
#     description = models.TextField(blank=True)

#     def __str__(self):
#         return self.machine_name


# class Device(models.Model):
#     device_id = models.AutoField(primary_key=True)
#     device_type = models.CharField(max_length=100)
#     device_name = models.CharField(max_length=100)

#     def __str__(self):
#         return self.device_name


# class ActualDeviceName(models.Model):
#     actual_device_name_id = models.AutoField(primary_key=True)
#     machine = models.ForeignKey(Machine, on_delete=models.CASCADE)
#     device = models.ForeignKey(Device, on_delete=models.CASCADE)
#     actual_device_name = models.CharField(max_length=100)

#     def __str__(self):
#         return self.actual_device_name


# class Parameter(models.Model):
#     parameter_id = models.AutoField(primary_key=True)
#     parameter_name = models.CharField(max_length=100)

#     def __str__(self):
#         return self.parameter_name


# class Data(models.Model):
#     data_id = models.AutoField(primary_key=True)
#     machine = models.ForeignKey(Machine, on_delete=models.CASCADE)
#     actual_device_name = models.ForeignKey(ActualDeviceName, on_delete=models.CASCADE)
#     parameter = models.ForeignKey(Parameter, on_delete=models.CASCADE)
#     value = models.CharField(max_length=100)
#     reading_time = models.DateTimeField()

#     def __str__(self):
#         return f"{self.machine.machine_name} - {self.parameter.parameter_name} @ {self.reading_time}"

# #timing model
# class Timing(models.Model):
#     timing_id = models.AutoField(primary_key=True)
#     machine = models.ForeignKey(Machine, on_delete=models.CASCADE)
#     from_time = models.IntegerField()
#     to_time = models.IntegerField()

#     def __str__(self):
#         return f"{self.machine.machine_name} | From {self.from_time} to {self.to_time}"