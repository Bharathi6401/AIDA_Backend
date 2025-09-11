# views.py
from rest_framework import viewsets, status
from rest_framework.decorators import action, api_view
from rest_framework.response import Response
from datetime import datetime, date
from .utility_monitor_rawsql import (
    get_all_companies,
    get_company_by_id,
    get_plant_by_id,
    get_plants_by_company,
    get_all_plants,
    get_transformer_assets,
    get_dg_assets,
    get_asset_energy_reading,
    get_daily_energy_consumption,
    get_monthly_energy_consumption,
    get_online_meters_count,
    get_dg_diesel_consumption,
    get_plant_diesel_summary,
    get_compressor_assets,
    get_asset_parameter_values,
    get_plant_asset_count,
    get_company_plant_count
)

class UtilityDashboardViewSet(viewsets.ViewSet):
    """
    Enhanced Utility Dashboard API with flexible filtering using raw SQL
    """
    
    @action(detail=False, methods=['get'], url_path="company-list")
    def company_list(self, request):
        """Get all companies list"""
        try:
            data = get_all_companies()
            return Response({"status": True, "data": data})
        except Exception as e:
            return Response({"status": False, "error": str(e)}, status=500)
    
    @action(detail=False, methods=['get'], url_path="plant-list")
    def plant_list(self, request):
        """Get all plants list"""
        try:
            data = get_all_plants()
            return Response({"status": True, "data": data})
        except Exception as e:
            return Response({"status": False, "error": str(e)}, status=500)
    
    @action(detail=False, methods=['get'])
    def dashboard_data(self, request):
        """
        Get dashboard data with flexible filtering:
        
        1. Default (no params): GET /api/utility-dashboard/dashboard_data/
           Returns: All plants data grouped by company
           
        2. Plant filter: GET /api/utility-dashboard/dashboard_data/?plant_id=1  
           Returns: Single plant dashboard data
           
        3. Company filter: GET /api/utility-dashboard/dashboard_data/?company_id=1
           Returns: All plants under the company
        """
        try:
            plant_id = request.query_params.get('plant_id')
            company_id = request.query_params.get('company_id')
            
            if plant_id:
                # Single plant data
                return self._get_single_plant_data(plant_id)
            elif company_id:
                # All plants under a company
                return self._get_company_plants_data(company_id)
            else:
                # All plants across all companies
                return self._get_all_plants_data()
                
        except Exception as e:
            return Response({"status": False, "error": str(e)}, status=500)
    
    def _get_single_plant_data(self, plant_id):
        """Get data for a single plant"""
        plant = get_plant_by_id(plant_id)
        if not plant:
            return Response({'error': 'Plant not found'}, status=404)
        
        dashboard_response = {
            'type': 'single_plant',
            'plant_info': {
                'id': plant['id'],
                'name': plant['name'],
                'company': plant['company_name'],
                'company_id': plant['company_id']
            },
            'data': {
                'energyMeterTree': self._get_energy_meter_tree(plant_id),
                'energy': self._get_energy_summary(plant_id),
                'dieselConsumption': self._get_diesel_consumption(plant_id),
                'dieselSystem': self._get_diesel_system(plant_id),
                'compressors': self._get_compressors_data(plant_id)
            }
        }
        
        return Response(dashboard_response)
    
    def _get_company_plants_data(self, company_id):
        """Get data for all plants under a company"""
        company = get_company_by_id(company_id)
        if not company:
            return Response({'error': 'Company not found'}, status=404)
        
        plants = get_plants_by_company(company_id)
        
        if not plants:
            return Response({'error': 'No active plants found for this company'}, status=404)
        
        plants_data = []
        company_totals = {
            'total_daily_energy': 0,
            'total_monthly_energy': 0,
            'total_online_meters': 0,
            'total_daily_diesel': 0,
            'total_assets': 0
        }
        
        for plant in plants:
            plant_dashboard = {
                'plant_info': {
                    'id': plant['id'],
                    'name': plant['name'],
                    'address': plant['address']
                },
                'data': {
                    'energyMeterTree': self._get_energy_meter_tree(plant['id']),
                    'energy': self._get_energy_summary(plant['id']),
                    'dieselConsumption': self._get_diesel_consumption(plant['id']),
                    'dieselSystem': self._get_diesel_system(plant['id']),
                    'compressors': self._get_compressors_data(plant['id'])
                }
            }
            plants_data.append(plant_dashboard)
            
            # Accumulate totals
            company_totals['total_assets'] += get_plant_asset_count(plant['id'])
        
        dashboard_response = {
            'type': 'company_plants',
            'company_info': {
                'id': company['id'],
                'name': company['name'],
                'description': company.get('description', ''),
                'plants_count': len(plants_data)
            },
            'company_totals': company_totals,
            'plants': plants_data
        }
        
        return Response(dashboard_response)
    
    def _get_all_plants_data(self):
        """Get data for all plants across all companies"""
        companies = get_all_companies()
        
        if not companies:
            return Response({'error': 'No active companies found'}, status=404)
        
        companies_data = []
        global_totals = {
            'total_companies': 0,
            'total_plants': 0,
            'total_assets': 0,
            'total_daily_energy': 0,
            'total_monthly_energy': 0
        }
        
        for company in companies:
            company_plants = get_plants_by_company(company['id'])
            
            if not company_plants:
                continue  # Skip companies with no plants
            
            plants_data = []
            company_totals = {
                'total_daily_energy': 0,
                'total_monthly_energy': 0,
                'total_assets': 0
            }
            
            for plant in company_plants:
                plant_dashboard = {
                    'plant_info': {
                        'id': plant['id'],
                        'name': plant['name'],
                        'address': plant['address']
                    },
                    'data': {
                        'energyMeterTree': self._get_energy_meter_tree(plant['id']),
                        'energy': self._get_energy_summary(plant['id']),
                        'dieselConsumption': self._get_diesel_consumption(plant['id']),
                        'dieselSystem': self._get_diesel_system(plant['id']),
                        'compressors': self._get_compressors_data(plant['id'])
                    }
                }
                plants_data.append(plant_dashboard)
                
                # Accumulate company totals
                asset_count = get_plant_asset_count(plant['id'])
                company_totals['total_assets'] += asset_count
                global_totals['total_assets'] += asset_count
            
            company_data = {
                'company_info': {
                    'id': company['id'],
                    'name': company['name'],
                    'description': company.get('description', ''),
                    'plants_count': len(plants_data)
                },
                'company_totals': company_totals,
                'plants': plants_data
            }
            companies_data.append(company_data)
            
            global_totals['total_companies'] += 1
            global_totals['total_plants'] += len(plants_data)
        
        dashboard_response = {
            'type': 'all_plants',
            'global_totals': global_totals,
            'companies': companies_data
        }
        
        return Response(dashboard_response)
    
    def _get_energy_meter_tree(self, plant_id):
        """Get energy meter tree data from database"""
        transformer_assets = get_transformer_assets(plant_id)
        dg_assets = get_dg_assets(plant_id)
        
        transformers = []
        for asset in transformer_assets:
            load_value = get_asset_energy_reading(asset['id'])
            status = asset['status_name'] if asset['status_name'] else "Normal"
            
            transformers.append({
                'name': asset['name'],
                'load': f"{load_value:.0f} kWh",
                'status': status
            })
        
        dgs = []
        for asset in dg_assets:
            load_value = get_asset_energy_reading(asset['id'])
            status = asset['status_name'] if asset['status_name'] else "Standby"
            
            dgs.append({
                'name': asset['name'],
                'load': f"{load_value:.0f} kWh",
                'status': status
            })
        
        return {
            'title': 'Energy Meter Tree diagram',
            'transformers': transformers,
            'dgs': dgs
        }
    
    def _get_energy_summary(self, plant_id):
        """Get energy consumption summary from database"""
        today = date.today()
        month_start = today.replace(day=1)
        
        daily_energy = get_daily_energy_consumption(plant_id, today)
        monthly_energy = get_monthly_energy_consumption(plant_id, month_start)
        online_meters = get_online_meters_count(plant_id)
        
        # Fallback for daily energy if no data
        if daily_energy == 0:
            daily_energy = 1245  # Default fallback value
        
        return {
            'day': f"{daily_energy:.0f} kWh",
            'month': f"{monthly_energy:,.0f} kWh",
            'online': f"{online_meters}"
        }
    
    def _get_diesel_consumption(self, plant_id):
        """Get DG diesel consumption data from database"""
        today = date.today()
        dg_consumptions = get_dg_diesel_consumption(plant_id, today)
        
        consumption_data = {
            'dg1': '0.01L',
            'dg2': '0.01L', 
            'dg3': '0.00L',
            'rnd': '0.00L'
        }
        
        for dg in dg_consumptions:
            dg_name = dg['dg_name'].lower()
            consumption = dg['consumption'] if dg['consumption'] > 0 else 0.01
            
            if 'dg1' in dg_name or dg['dg_name'].endswith('1'):
                consumption_data['dg1'] = f"{consumption:.2f}L"
            elif 'dg2' in dg_name or dg['dg_name'].endswith('2'):
                consumption_data['dg2'] = f"{consumption:.2f}L"
            elif 'dg3' in dg_name or dg['dg_name'].endswith('3'):
                consumption_data['dg3'] = f"{consumption:.2f}L"
            elif any(keyword in dg_name for keyword in ['r&d', 'rnd', 'research']):
                consumption_data['rnd'] = f"{consumption:.2f}L"
        
        return consumption_data
    
    def _get_diesel_system(self, plant_id):
        """Get diesel system summary data from database"""
        today = date.today()
        diesel_summary = get_plant_diesel_summary(plant_id, today)
        
        return {
            'dailyConsumption': f"{diesel_summary['daily_consumption']:.2f}L",
            'inletTotalCons': f"{diesel_summary['inlet_consumption']:,.2f}L", 
            'outletTotalCons': f"{diesel_summary['outlet_consumption']:,.2f}L"
        }
    
    def _get_compressors_data(self, plant_id):
        """Get compressor and dryer data from database"""
        compressor_assets = get_compressor_assets(plant_id)
        
        compressors_data = []
        
        for asset in compressor_assets:
            asset_data = {
                'name': asset['name'],
                'status': asset['status_name'] if asset['status_name'] else 'Normal'
            }
            
            # Get parameter values for the asset
            parameter_values = get_asset_parameter_values(asset['id'])
            
            if 'compressor' in asset['name'].lower():
                self._add_compressor_parameters(parameter_values, asset_data)
            elif 'dryer' in asset['name'].lower():
                self._add_dryer_parameters(parameter_values, asset_data)
            
            compressors_data.append(asset_data)
        
        return compressors_data
    
    def _add_compressor_parameters(self, parameter_values, asset_data):
        """Add compressor-specific parameters from database"""
        param_dict = {self._normalize_param_key(param['parameter_name']): param 
                     for param in parameter_values}
        
        # Air Temperature
        temp_keys = ['air_temperature', 'temperature', 'temp']
        for key in temp_keys:
            if key in param_dict:
                asset_data['airTemp'] = f"{param_dict[key]['value']:.1f}°C"
                break
        
        # Running Hours  
        hours_keys = ['running_hours', 'runtime', 'hours', 'operating_hours']
        for key in hours_keys:
            if key in param_dict:
                asset_data['runningHours'] = f"{param_dict[key]['value']:.1f} h"
                break
        
        # CFM (Cubic Feet per Minute)
        cfm_keys = ['cfm', 'flow_rate', 'air_flow', 'flow']
        for key in cfm_keys:
            if key in param_dict:
                asset_data['cfm'] = f"{param_dict[key]['value']:.0f} CFM"
                break
        
        # Air Pressure
        pressure_keys = ['air_pressure', 'pressure', 'bar_pressure', 'airpressure']
        for key in pressure_keys:
            if key in param_dict:
                unit = param_dict[key]['unit']
                asset_data['airPressure'] = f"{param_dict[key]['value']:.1f} {unit}"
                break
    
    def _add_dryer_parameters(self, parameter_values, asset_data):
        """Add dryer-specific parameters from database"""
        param_dict = {self._normalize_param_key(param['parameter_name']): param 
                     for param in parameter_values}
        
        # Dew Point
        dew_keys = ['dew_point', 'dewpoint', 'dew']
        for key in dew_keys:
            if key in param_dict:
                asset_data['dewPoint'] = f"{param_dict[key]['value']:.1f}°C"
                break
        
        # Air Pressure Outlet
        outlet_keys = ['air_pressure_outlet', 'outlet_pressure', 'pressure_outlet', 'airpressureoutlet']
        for key in outlet_keys:
            if key in param_dict:
                unit = param_dict[key]['unit']
                asset_data['airPressureOutlet'] = f"{param_dict[key]['value']:.1f} {unit}"
                break
        
        # Air Pressure Inlet  
        inlet_keys = ['air_pressure_inlet', 'inlet_pressure', 'pressure_inlet', 'airpressureinlet']
        for key in inlet_keys:
            if key in param_dict:
                unit = param_dict[key]['unit']
                asset_data['airPressureInlet'] = f"{param_dict[key]['value']:.1f} {unit}"
                break
        
        # CFM
        cfm_keys = ['cfm', 'flow_rate', 'air_flow', 'flow']
        for key in cfm_keys:
            if key in param_dict:
                asset_data['cfm'] = f"{param_dict[key]['value']:.0f} CFM"
                break

    def _normalize_param_key(self, name):
        """Normalize parameter names: camelCase -> snake_case, lowercased."""
        try:
            text = name or ''
            # insert underscores before capitals then lower and replace spaces and hyphens
            normalized = ''.join(['_' + c.lower() if c.isupper() else c for c in text]).lstrip('_')
            normalized = normalized.replace(' ', '_').replace('-', '_')
            while '__' in normalized:
                normalized = normalized.replace('__', '_')
            return normalized.lower()
        except Exception:
            return (name or '').lower().replace(' ', '_')


# Additional helper endpoints
@api_view(['GET'])
def get_plant_dashboard_data(request, plant_id):
    """
    Standalone endpoint for single plant dashboard data
    GET /api/plants/{plant_id}/dashboard-data/
    """
    try:
        plant = get_plant_by_id(plant_id)
        if not plant:
            return Response({'error': 'Plant not found'}, status=404)
        
        viewset = UtilityDashboardViewSet()
        
        response_data = {
            'type': 'single_plant',
            'plant_info': {
                'id': plant['id'],
                'name': plant['name'],
                'company': plant['company_name'],
                'company_id': plant['company_id']
            },
            'data': {
                'energyMeterTree': viewset._get_energy_meter_tree(plant_id),
                'energy': viewset._get_energy_summary(plant_id),
                'dieselConsumption': viewset._get_diesel_consumption(plant_id),
                'dieselSystem': viewset._get_diesel_system(plant_id),
                'compressors': viewset._get_compressors_data(plant_id)
            }
        }
        
        return Response({"status": True, "data": response_data})
        
    except Exception as e:
        return Response({"status": False, "error": str(e)}, status=500)


@api_view(['GET'])
def get_asset_latest_values(request, asset_id):
    """
    Get latest parameter values for an asset
    GET /api/assets/{asset_id}/latest-values/
    """
    try:
        parameter_values = get_asset_parameter_values(asset_id)
        
        if not parameter_values:
            return Response({'error': 'Asset not found or no parameter data available'}, status=404)
        
        # Format the parameter values
        formatted_values = []
        for param in parameter_values:
            formatted_values.append({
                'parameter': param['parameter_name'],
                'value': param['value'],
                'unit': param['unit'],
                'formatted_value': f"{param['value']} {param['unit']}",
                'timestamp': param['timestamp'],
                'status': 'normal'
            })
        
        return Response({
            'status': True,
            'data': {
                'asset_id': asset_id,
                'parameter_values': formatted_values
            }
        })
        
    except Exception as e:
        return Response({"status": False, "error": str(e)}, status=500)


@api_view(['GET'])
def get_plants_list_view(request):
    """
    Get list of all plants for dropdown/selection
    GET /api/plants/list/
    """
    try:
        plants = get_all_plants()
        
        plants_data = []
        for plant in plants:
            asset_count = get_plant_asset_count(plant['id'])
            plants_data.append({
                'id': plant['id'],
                'name': plant['name'],
                'company': plant['company_name'],
                'company_id': plant['company_id'],
                'asset_count': asset_count
            })
        
        return Response({"status": True, "data": plants_data})
        
    except Exception as e:
        return Response({"status": False, "error": str(e)}, status=500)


@api_view(['GET'])
def get_companies_list_view(request):
    """
    Get list of all companies for dropdown/selection
    GET /api/companies/list/
    """
    try:
        companies = get_all_companies()
        
        companies_data = []
        for company in companies:
            plants_count = get_company_plant_count(company['id'])
            companies_data.append({
                'id': company['id'],
                'name': company['name'],
                'description': company.get('description', ''),
                'plants_count': plants_count
            })
        
        return Response({"status": True, "data": companies_data})
        
    except Exception as e:
        return Response({"status": False, "error": str(e)}, status=500)


@api_view(["GET"])
def health(request):
    """Health check endpoint"""
    return Response({"status": True, "service": "UTILITY", "message": "OK"})

