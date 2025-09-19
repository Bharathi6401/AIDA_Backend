from django.db import models


class CommonMst(models.Model):
    master_id = models.AutoField(primary_key=True)
    master_table_name = models.CharField(max_length=50, unique=True)
    display_name = models.CharField(max_length=100, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = False  
        db_table = 'common_mst'



class StateMst(models.Model):
    state_id = models.AutoField(primary_key=True)
    state_name = models.CharField(max_length=50, null=True, blank=True)
    is_active = models.BooleanField(null=True, blank=True)
    country = models.ForeignKey("CountryMst", on_delete=models.CASCADE, null=True, db_column='country_id')

    class Meta:
        managed = False 
        db_table = 'state_mst'

class LocationMst(models.Model):
    country = models.ForeignKey("CountryMst", on_delete=models.CASCADE, null=True, db_column='country_id')
    city = models.CharField(max_length=100, null=True, blank=True)
    city_code = models.CharField(max_length=10, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = False  
        db_table = 'location_mst'


class CountryMst(models.Model):
    country = models.CharField(max_length=100, unique=True)
    country_code = models.CharField(max_length=10, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = False 
        db_table = 'country_mst'

class EmploymentMst(models.Model):
    employment_id = models.AutoField(primary_key=True)
    employment_type = models.CharField(max_length=50, unique=True)
    is_active = models.BooleanField(null=True, blank=True)
    created_by = models.ForeignKey('UsersMst', on_delete=models.CASCADE, null=True, db_column='created_by')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False 
        db_table = 'employment_mst'

class PlantMst(models.Model):
    plant_id = models.AutoField(primary_key=True)
    plant_name = models.CharField(max_length=50, unique=True)
    is_active = models.BooleanField(null=True, blank=True)
    created_by = models.ForeignKey('UsersMst', on_delete=models.CASCADE, null=True, db_column='created_by')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False  
        db_table = 'plant_mst'

class LineMst(models.Model):
    line_id = models.AutoField(primary_key=True)
    line_name = models.CharField(max_length=50, unique=True)
    is_active = models.BooleanField(default=True)
    plant = models.ForeignKey('PlantMst', on_delete=models.CASCADE, null=True, db_column='plant')
    created_by = models.ForeignKey('UsersMst', on_delete=models.CASCADE, null=True, db_column='created_by')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False  
        db_table = 'line_mst'

class ShiftMst(models.Model):
    shift_name = models.CharField(max_length=50)
    start_time = models.TimeField()
    end_time = models.TimeField()
    created_by = models.ForeignKey('UsersMst', on_delete=models.CASCADE, null=True, db_column='created_by')
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'shift_mst'




class GenderMst(models.Model):
    gender_id = models.AutoField(primary_key=True)
    gender = models.CharField(max_length=50, null=True, blank=True)
    is_active = models.BooleanField(null=True, blank=True)
    created_by = models.ForeignKey('UsersMst', on_delete=models.CASCADE, null=True, db_column='created_by')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False  
        db_table = 'gender_mst'

class DepartmentMst(models.Model):
    department_id = models.AutoField(primary_key=True)
    department_name = models.CharField(max_length=50, null=True, blank=True)
    is_active = models.BooleanField(null=True, blank=True)
    created_by = models.ForeignKey('UsersMst', on_delete=models.CASCADE, null=True, db_column='created_by')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False  
        db_table = 'department_mst'




class UsersMst(models.Model):
    username = models.CharField(max_length=255, null=True, blank=True)
    usertype = models.SmallIntegerField(null=True, blank=True)
    gender = models.ForeignKey('GenderMst', on_delete=models.CASCADE, null=True, db_column='gender')
    employee_id = models.CharField(max_length=100, null=True, blank=True)
    designation = models.ForeignKey('DesignationMst', on_delete=models.CASCADE, null=True, db_column='designation')
    state = models.ForeignKey('StateMst', on_delete=models.CASCADE, null=True, db_column='state')
    address = models.TextField(null=True, blank=True)
    employment_type = models.ForeignKey('EmploymentMst', on_delete=models.CASCADE, null=True, db_column='employment_type')
    password = models.CharField(max_length=255, null=True, blank=True)
    plant_location = models.ForeignKey('StateMst', on_delete=models.CASCADE, null=True, db_column='plant_location', related_name='plant_location_state')
    email = models.CharField(max_length=255, null=True, blank=True)
    contact = models.CharField(max_length=255, null=True, blank=True)
    line = models.ForeignKey('LineMst', on_delete=models.CASCADE, null=True, db_column='line')
    plant = models.ForeignKey('PlantMst', on_delete=models.CASCADE, null=True, db_column='plant')
    department = models.ForeignKey('DepartmentMst', on_delete=models.CASCADE, null=True, db_column='department')
    isactive = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False
        db_table = 'users_mst'


class UserType(models.Model):
    user_type = models.CharField(max_length=50, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)
    # created_by = models.ForeignKey('UsersMst', on_delete=models.CASCADE, blank=True,null=True, db_column='created_by')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False  
        db_table = 'user_type'

class DesignationMst(models.Model):
    designation_id = models.AutoField(primary_key=True)
    designation_name = models.CharField(max_length=50, unique=True)
    is_active = models.BooleanField(null=True, blank=True)
    user_type = models.ForeignKey('UserType', on_delete=models.CASCADE, null=True, db_column='user_type_id')
    created_by = models.ForeignKey(UsersMst, on_delete=models.CASCADE, null=True, db_column='created_by')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)


    class Meta:
        managed = False  
        db_table = 'designation_mst'


class MaintanenceTypeMst(models.Model):
    service_id = models.AutoField(primary_key=True)
    service_name = models.CharField(max_length=50, null=True, blank=True)
    is_active = models.BooleanField(null=True, blank=True)
    created_by = models.ForeignKey(UsersMst, on_delete=models.CASCADE, null=True, db_column='created_by')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False
        db_table = 'maintanence_type_mst'


class ModelMaster(models.Model):
    model_id = models.CharField(max_length=255, unique=True)
    machine_name = models.CharField(max_length=255)
    oem = models.CharField(max_length=255, null=True, blank=True)
    oem_contact = models.BigIntegerField(null=True, blank=True)
    amc_start_date = models.DateField(null=True, blank=True)
    amc_end_date = models.DateField(null=True, blank=True)
    renewal_date = models.DateField(null=True, blank=True)
    oem_visit_date = models.DateField(null=True, blank=True)
    warranty_renewal_date = models.DateField(null=True, blank=True)
    model_plant = models.ForeignKey(PlantMst, on_delete=models.CASCADE, null=True, db_column='model_plant')
    model_line = models.ForeignKey(LineMst, on_delete=models.CASCADE, null=True, db_column='model_line')
    location = models.ForeignKey(StateMst, on_delete=models.CASCADE, null=True, db_column='location')
    department = models.ForeignKey(DepartmentMst, on_delete=models.CASCADE, null=True, db_column='department')
    status = models.BooleanField(default=True)
    created_by = models.ForeignKey(UsersMst, on_delete=models.CASCADE, null=True, db_column='created_by')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False 
        db_table = 'model_master'

class ModuleMaster(models.Model):
    module_name = models.CharField(max_length=64, unique=True)
    is_active = models.BooleanField(null=True, blank=True)
    created_by = models.ForeignKey(UsersMst, on_delete=models.CASCADE, null=True, db_column='created_by')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False  
        db_table = 'module_master'


class TaskBoard(models.Model):
    task_id = models.AutoField(primary_key=True)
    asset_master = models.ForeignKey(ModelMaster, on_delete=models.CASCADE, null=True, db_column='asset_master_id')
    assigned_to = models.ForeignKey(UsersMst, on_delete=models.CASCADE, db_column='assigned_to')
    assigned_at = models.DateTimeField(null=True, blank=True)
    description = models.TextField(null=True, blank=True)
    is_active = models.BooleanField(null=True, blank=True)
    is_scheduled = models.BooleanField(null=True, blank=True)
    maintanence_type = models.ForeignKey(MaintanenceTypeMst, on_delete=models.CASCADE, null=True, db_column='maintanence_type')
    date = models.DateField(null=True, blank=True)
    status = models.IntegerField(default=0)
    approved_at = models.DateTimeField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(UsersMst, on_delete=models.CASCADE, related_name='task_created_by', db_column='created_by')
    image = models.ForeignKey('TaskImgFile', on_delete=models.CASCADE, db_column='image', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False
        db_table = 'task_board'


class TaskImgFile(models.Model):
    image_name = models.CharField(max_length=255)
    image_file_path = models.TextField()
    uploaded_at = models.DateTimeField(null=True, blank=True)
    filetype = models.CharField(max_length=50, null=True, blank=True)
    file_size = models.BigIntegerField(null=True, blank=True)
    isactive = models.BooleanField(default=True)
    created_at = models.DateTimeField(null=True, blank=True)
    machine = models.ForeignKey(ModelMaster, on_delete=models.CASCADE, null=True, db_column='machine_id')

    class Meta:
        managed = False
        db_table = 'task_img_file'

class TaskSummaryMst(models.Model):
    task = models.ForeignKey(TaskBoard, on_delete=models.CASCADE, db_column='task_id')
    issue = models.CharField(max_length=100, null=True, blank=True)
    action_taken = models.CharField(max_length=200, null=True, blank=True)
    pending_action = models.CharField(max_length=100, null=True, blank=True)
    updated_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'task_summary_mst'

class AssetShiftIncharge(models.Model):
    asset_master = models.ForeignKey(ModelMaster, on_delete=models.CASCADE, null=True, db_column='asset_master_id')
    shift = models.ForeignKey(ShiftMst, on_delete=models.SET_NULL, null=True, db_column='shift_id')
    user_master = models.ForeignKey(UsersMst, on_delete=models.CASCADE, null=True, db_column='user_master_id', related_name='incharge_user')
    created_by = models.ForeignKey(UsersMst, on_delete=models.CASCADE, null=True, db_column='created_by', related_name='created_incharge')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = False
        db_table = 'asset_shift_incharge'



class BloodGroup(models.Model):
    blood_group_name = models.CharField(max_length=10)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(UsersMst,on_delete=models.CASCADE,related_name='created_bloodgroups',null=True,blank=True, db_column='created_by')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False
        db_table = 'blood_group'
    def save(self, *args, **kwargs):
        # If this is a new instance and created_by is not set
        if not self.pk and not self.created_by:
            # You can get the current user from the request context
            # This requires passing the user when calling save()
            user = kwargs.pop('user', None)
            if user:
                self.created_by = user
        super().save(*args, **kwargs)

    def __str__(self):
        return self.blood_group_name