"""
Chart Generation Pipeline

Orchestrates the complete chart generation process using all generators.
"""

import logging
from .department_generator import DepartmentGenerator
from .supervisor_generator import SupervisorGenerator
from .employee_generator import EmployeeGenerator


class ChartPipeline:
    """
    Main pipeline for generating all charts for departments.
    
    Orchestrates:
    1. Department-level charts
    2. Supervisor charts (including individual + supervisor-specific)
    3. Employee charts
    
    Provides a clean interface to replace the monolithic generate_charts() function.
    """
    
    def __init__(self):
        self.generators = {}
        self.data_cache = {}  # Cache data per department to avoid multiple loads
        
    def generate_all_charts(self, department_id=None):
        """
        Generate charts for all departments or a specific department.
        
        Args:
            department_id (str, optional): Specific department ID, or None for all departments
            
        Returns:
            bool: Success status
        """
        try:
            logging.info(f"🔄 ChartPipeline.generate_all_charts called with department_id={department_id}")
            
            if department_id is None:
                # Generate for all departments
                from data.department_config import DEPARTMENT_CONFIG
                departments = DEPARTMENT_CONFIG.keys()
                results = {}
                
                for dept_id in departments:
                    logging.info(f"Starting chart generation for department: {dept_id}")
                    results[dept_id] = self.generate_charts_for_department(dept_id)
                    
                success_count = sum(results.values())
                total_count = len(results)
                
                logging.info(f"Chart generation complete: {success_count}/{total_count} departments successful")
                return success_count == total_count
            else:
                # Generate for specific department
                logging.info(f"🎯 Generating charts for single department: {department_id}")
                return self.generate_charts_for_department(department_id)
                
        except Exception as e:
            logging.error(f"Error in chart generation pipeline: {e}")
            import traceback
            logging.error(traceback.format_exc())
            return False
    
    def generate_charts_for_department(self, department_id):
        """
        Generate all charts for a specific department.
        
        Args:
            department_id (str): Department identifier
            
        Returns:
            bool: Success status
        """
        try:
            logging.info(f"=== Starting chart generation for {department_id} ===")
            
            # Load data once for the entire department and cache it
            logging.info(f"📊 Loading data for {department_id} (this will only happen once)")
            all_data = self._get_cached_data(department_id)
            
            # Get employee/supervisor lists 
            from chart_generation.core import DataManager
            data_manager = DataManager(department_id)
            current_employees = data_manager.get_current_employees()
            current_supervisors = data_manager.get_supervisors()
            
            # Step 1: Generate department-level charts
            logging.info(f"Step 1: Generating department-level charts for {department_id}")
            dept_success = self._generate_department_charts(department_id, all_data, current_employees, current_supervisors)
            logging.info(f"Step 1 complete: {'✅' if dept_success else '❌'}")
            
            # Step 2: Generate supervisor charts
            logging.info(f"Step 2: Generating supervisor charts for {department_id}")
            supervisor_success = self._generate_all_supervisor_charts_with_data(department_id, all_data, current_supervisors, current_employees)
            logging.info(f"Step 2 complete: {'✅' if supervisor_success else '❌'}")
            
            # Step 3: Generate employee charts  
            logging.info(f"Step 3: Generating employee charts for {department_id}")
            employee_success = self._generate_all_employee_charts_with_data(department_id, all_data, current_employees)
            logging.info(f"Step 3 complete: {'✅' if employee_success else '❌'}")
            
            # Summary
            total_success = dept_success and supervisor_success and employee_success
            logging.info(f"=== Chart generation for {department_id} complete: {'✅ SUCCESS' if total_success else '❌ PARTIAL FAILURE'} ===")
            
            return total_success
            
        except Exception as e:
            logging.error(f"Error generating charts for department {department_id}: {e}")
            import traceback
            logging.error(traceback.format_exc())
            return False
    
    def _get_cached_data(self, department_id):
        """Get cached data for department, loading it if not already cached"""
        if department_id not in self.data_cache:
            logging.info(f"Loading data for {department_id} for the first time...")
            from chart_generation.core import DataManager
            data_manager = DataManager(department_id)
            self.data_cache[department_id] = data_manager.load_all_data()
            logging.info(f"Data cached for {department_id}")
        else:
            logging.info(f"Using cached data for {department_id}")
        
        return self.data_cache[department_id]
    
    def _generate_department_charts(self, department_id, all_data, current_employees, current_supervisors):
        """Generate department-level charts with provided data"""
        try:
            dept_generator = self._get_department_generator(department_id)
            # Pass data directly instead of letting generator load it
            return dept_generator.generate_department_charts_with_data(all_data, current_employees, current_supervisors)
        except Exception as e:
            logging.error(f"Error generating department charts: {e}")
            return False
    
    def _generate_all_supervisor_charts_with_data(self, department_id, all_data, supervisors, current_employees):
        """Generate charts for all supervisors with provided data"""
        try:
            if not supervisors:
                logging.info("No supervisors found for this department")
                return True
            
            supervisor_generator = self._get_supervisor_generator(department_id)
            success_count = 0
            
            for supervisor in supervisors:
                try:
                    is_also_employee = supervisor in current_employees
                    success = supervisor_generator.generate_charts_for_supervisor_with_data(supervisor, all_data, is_also_employee)
                    if success:
                        success_count += 1
                except Exception as e:
                    logging.error(f"Failed to generate charts for supervisor {supervisor}: {e}")
            
            logging.info(f"Generated charts for {success_count}/{len(supervisors)} supervisors")
            return success_count > 0
            
        except Exception as e:
            logging.error(f"Error generating supervisor charts: {e}")
            return False
    
    def _generate_all_employee_charts_with_data(self, department_id, all_data, employees):
        """Generate charts for all employees with provided data"""
        try:
            if not employees:
                logging.info("No employees found for this department")
                return True
            
            employee_generator = self._get_employee_generator(department_id)
            success_count = 0
            
            for employee in employees:
                try:
                    success = employee_generator.generate_charts_for_employee_with_data(employee, all_data)
                    if success:
                        success_count += 1
                except Exception as e:
                    logging.error(f"Failed to generate charts for employee {employee}: {e}")
            
            logging.info(f"Generated charts for {success_count}/{len(employees)} employees")
            return success_count > 0
            
        except Exception as e:
            logging.error(f"Error generating employee charts: {e}")
            return False
    
    def _get_department_generator(self, department_id):
        """Get or create department generator for the department"""
        key = f"dept_{department_id}"
        if key not in self.generators:
            self.generators[key] = DepartmentGenerator(department_id)
        return self.generators[key]
    
    def _get_supervisor_generator(self, department_id):
        """Get or create supervisor generator for the department"""
        key = f"supervisor_{department_id}"
        if key not in self.generators:
            self.generators[key] = SupervisorGenerator(department_id)
        return self.generators[key]
    
    def _get_employee_generator(self, department_id):
        """Get or create employee generator for the department"""
        key = f"employee_{department_id}"
        if key not in self.generators:
            self.generators[key] = EmployeeGenerator(department_id)
        return self.generators[key]


def generate_charts_refactored(department_id=None):
    """
    Refactored chart generation function using the new pipeline.
    
    This function provides the same interface as the original generate_charts()
    but uses the new modular architecture internally.
    
    Args:
        department_id (str, optional): Department to generate charts for
        
    Returns:
        bool: Success status
    """
    pipeline = ChartPipeline()
    return pipeline.generate_all_charts(department_id) 