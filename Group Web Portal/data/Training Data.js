/**
 * Google Apps Script to fetch training data for department members - CORRECTED VERSION
 * Sheet ID: 1AqbZeNBMkEzhfCJ1MS2CJBefVtBxKQTgtyszuzMe_Lw
 */

const SHEET_ID = '1AqbZeNBMkEzhfCJ1MS2CJBefVtBxKQTgtyszuzMe_Lw';
const SKILLS_MASTER_TAB = 'Skills Master List';
const MASTER_DATA_TAB = 'Master Data';

/**
 * Main function to get training data for a department
 * @param {Array} employeeNames - Array of employee names in "First Last" format
 * @param {string} skillSet - The skill set to filter by (e.g., "MET", "CMP")
 * @return {Object} Training data including skills and employee training status
 */
function getTrainingData(employeeNames, skillSet) {
  try {
    const spreadsheet = SpreadsheetApp.openById(SHEET_ID);
    
    // Get department-specific skills
    const departmentSkills = getDepartmentSkills(spreadsheet, skillSet);
    
    // Get training data for employees
    const employeeTrainingData = getEmployeeTrainingData(spreadsheet, employeeNames, departmentSkills);
    
    return {
      status: 'success',
      data: {
        skills: departmentSkills.map(skill => skill.code),
        skillDetails: departmentSkills,
        employees: employeeTrainingData
      }
    };
    
  } catch (error) {
    console.error('Error in getTrainingData:', error);
    return {
      status: 'error',
      message: error.toString(),
      data: {
        skills: [],
        skillDetails: [],
        employees: {}
      }
    };
  }
}

/**
 * Get department-specific skills from Skills Master List tab
 * @param {Spreadsheet} spreadsheet - The Google Spreadsheet object
 * @param {string} skillSet - The skill set to filter by
 * @return {Array} Array of skill objects with code, description, category, skillLevel, and skillSet
 */
function getDepartmentSkills(spreadsheet, skillSet) {
  const skillsSheet = spreadsheet.getSheetByName(SKILLS_MASTER_TAB);
  if (!skillsSheet) {
    throw new Error(`Sheet "${SKILLS_MASTER_TAB}" not found`);
  }
  
  const data = skillsSheet.getDataRange().getValues();
  const skills = [];
  
  // Skip header row (assuming row 1 is headers)
  for (let i = 1; i < data.length; i++) {
    const row = data[i];
    
    // Safely get values with bounds checking
    const skillCode = row[0]; // Column A - Skill Code
    const skillCategory = (row.length > 1 && row[1]) ? row[1] : 'General'; // Column B - Skill Category
    const skillDescription = (row.length > 2 && row[2]) ? row[2] : skillCode; // Column C - Individual Skill Description
    const skillLevel = (row.length > 3 && row[3]) ? row[3] : null; // Column D - Skill Level
    const skillSetValue = (row.length > 4 && row[4]) ? row[4] : null; // Column E - Skill Set
    
    // Skip empty rows or rows without required data
    if (!skillCode || !skillSetValue) {
      continue;
    }
    
    if (skillSetValue.toString().trim().toUpperCase() === skillSet.toUpperCase()) {
      skills.push({
        code: skillCode,
        description: skillDescription,
        category: skillCategory,
        skillLevel: skillLevel, // <-- Added this line
        skillSet: skillSetValue
      });
    }
  }
  
  console.log(`Found ${skills.length} skills for skill set: ${skillSet}`);
  return skills;
}

/**
 * Get training data for employees from Master Data tab
 * @param {Spreadsheet} spreadsheet - The Google Spreadsheet object
 * @param {Array} employeeNames - Array of employee names
 * @param {Array} departmentSkills - Array of department skill objects
 * @return {Object} Dictionary of employee training data
 */
function getEmployeeTrainingData(spreadsheet, employeeNames, departmentSkills) {
  const masterDataSheet = spreadsheet.getSheetByName(MASTER_DATA_TAB);
  if (!masterDataSheet) {
    throw new Error(`Sheet "${MASTER_DATA_TAB}" not found`);
  }
  
  const data = masterDataSheet.getDataRange().getValues();
  const employeeData = {};
  
  // Initialize employee data structure
  employeeNames.forEach(name => {
    employeeData[name] = {};
  });
  
  // Get skill codes for quick lookup
  const skillCodes = departmentSkills.map(skill => skill.code);
  console.log(`Looking for ${skillCodes.length} skill codes:`, skillCodes.slice(0, 5)); // Show first 5
  console.log(`Looking for ${employeeNames.length} employees:`, employeeNames);
  
  // Debug: Check first few rows of Master Data
  console.log(`Master Data has ${data.length} rows`);
  if (data.length > 1) {
    console.log('Row 0 (Title):', data[0]);
    if (data.length > 1) {
      console.log('Row 1 (Headers):', data[1]);
    }
    if (data.length > 2) {
      console.log('Row 2 (First Data):', data[2]);
    }
  }
  
  let matchCount = 0;
  let employeeMatches = 0;
  let skillMatches = 0;
  
  // Process Master Data (skip TWO header rows - row 0 is title, row 1 is headers)
  for (let i = 2; i < data.length; i++) {
    const row = data[i];
    const skillNumber = row[0]; // Column A - Skill Number (FIXED!)
    const employeeName = row[1]; // Column B - Employee Name
    const trainingStatus = row[3]; // Column D - Training Status
    const trainingDate = row[4]; // Column E - Training Date
    
    // Debug logging for first few rows
    if (i <= 6) {
      console.log(`Row ${i}: Skill="${skillNumber}", Employee="${employeeName}", Status="${trainingStatus}"`);
    }
    
    // Check employee name match
    const employeeMatch = employeeNames.includes(employeeName);
    if (employeeMatch) employeeMatches++;
    
    // Check skill code match (convert both to string for comparison)
    const skillMatch = skillCodes.includes(skillNumber) || skillCodes.includes(String(skillNumber));
    if (skillMatch) skillMatches++;
    
    // Check if this employee is in our list and skill is relevant
    if (employeeMatch && skillMatch) {
      matchCount++;
      if (!employeeData[employeeName]) {
        employeeData[employeeName] = {};
      }
      
      employeeData[employeeName][skillNumber] = {
        status: trainingStatus || 'No Entry',
        date: trainingDate ? formatDate(trainingDate) : null
      };
      
      if (matchCount <= 3) {
        console.log(`MATCH ${matchCount}: ${employeeName} -> ${skillNumber} (${trainingStatus})`);
      }
    }
  }
  
  console.log(`Debug Summary:`);
  console.log(`- Total data rows processed: ${data.length - 2}`);
  console.log(`- Employee name matches found: ${employeeMatches}`);
  console.log(`- Skill code matches found: ${skillMatches}`);
  console.log(`- Combined matches (training records): ${matchCount}`);
  console.log(`Processed training data for ${Object.keys(employeeData).length} employees`);
  
  return employeeData;
}

/**
 * Format date to YYYY-MM-DD string
 * @param {Date|string} date - Date to format
 * @return {string} Formatted date string
 */
function formatDate(date) {
  if (!date) return null;
  
  try {
    if (typeof date === 'string') {
      date = new Date(date);
    }
    
    if (date instanceof Date && !isNaN(date)) {
      return date.getFullYear() + '-' + 
             String(date.getMonth() + 1).padStart(2, '0') + '-' + 
             String(date.getDate()).padStart(2, '0');
    }
  } catch (error) {
    console.error('Error formatting date:', error);
  }
  
  return null;
}

/**
 * Web app entry point for HTTP requests
 * @param {Object} e - Event object containing request parameters
 * @return {Object} JSON response
 */
function doGet(e) {
  try {
    const params = e.parameter;
    const employeeNamesParam = params.employees;
    const skillSet = params.skillSet;
    
    if (!employeeNamesParam || !skillSet) {
      return ContentService
        .createTextOutput(JSON.stringify({
          status: 'error',
          message: 'Missing required parameters: employees and skillSet'
        }))
        .setMimeType(ContentService.MimeType.JSON);
    }
    
    // Parse employee names (expecting comma-separated list)
    const employeeNames = employeeNamesParam.split(',').map(name => name.trim());
    
    const result = getTrainingData(employeeNames, skillSet);
    
    return ContentService
      .createTextOutput(JSON.stringify(result))
      .setMimeType(ContentService.MimeType.JSON);
      
  } catch (error) {
    console.error('Error in doGet:', error);
    return ContentService
      .createTextOutput(JSON.stringify({
        status: 'error',
        message: error.toString()
      }))
      .setMimeType(ContentService.MimeType.JSON);
  }
}

/**
 * Test function for development
 */
function testScript() {
  const testEmployees = ['Mark Trozzi', 'Andy Tempalski', 'Nicholas Guy'];
  const testSkillSet = 'Metrology Technician';
  
  const result = getTrainingData(testEmployees, testSkillSet);
  console.log('Test result:', JSON.stringify(result, null, 2));
  
  return result;
}

/**
 * Helper function to check what skill sets exist and what skill numbers they contain
 */
function debugSkillSets() {
  try {
    const spreadsheet = SpreadsheetApp.openById(SHEET_ID);
    const skillsSheet = spreadsheet.getSheetByName(SKILLS_MASTER_TAB);
    const data = skillsSheet.getDataRange().getValues();
    
    const skillSets = {};
    
    for (let i = 1; i < data.length; i++) {
      const row = data[i];
      const skillCode = row[0];
      const skillSetValue = row[4];
      
      if (skillSetValue) {
        if (!skillSets[skillSetValue]) {
          skillSets[skillSetValue] = [];
        }
        skillSets[skillSetValue].push(skillCode);
      }
    }
    
    console.log('Available Skill Sets:');
    Object.keys(skillSets).forEach(skillSet => {
      console.log(`${skillSet}: ${skillSets[skillSet].length} skills (${skillSets[skillSet].slice(0, 3).join(', ')}...)`);
    });
    
    return skillSets;
  } catch (error) {
    console.error('Error in debugSkillSets:', error);
    return {};
  }
} 