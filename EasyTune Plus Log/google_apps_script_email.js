/**
 * Google Apps Script for EasyTune Plus Email Notifications
 * 
 * SETUP INSTRUCTIONS:
 * 1. Go to script.google.com
 * 2. Create a new project
 * 3. Replace the default code with this script
 * 4. Update the SUPERVISOR_EMAIL constant below
 * 5. Deploy as a web app with "Execute as: Me" and "Who has access: Anyone"
 * 6. Copy the deployment URL and add it to your Flask app config
 */

// =============================================================================
// CONFIGURATION
// =============================================================================
// Email address is passed dynamically from Flask app - no configuration needed here

// =============================================================================
// MAIN WEBHOOK FUNCTION
// =============================================================================

function doPost(e) {
  try {
    // Parse the incoming webhook data
    const data = JSON.parse(e.postData.contents);
    
    console.log('Received webhook data:', data);
    
    // Validate required fields
    if (!data.so_number) {
      return ContentService
        .createTextOutput(JSON.stringify({success: false, error: 'SO number required'}))
        .setMimeType(ContentService.MimeType.JSON);
    }
    
    // Send the email notification
    const emailResult = sendReviewNotification(data);
    
    if (emailResult.success) {
      console.log('Email sent successfully for SO', data.so_number);
      return ContentService
        .createTextOutput(JSON.stringify({success: true, message: 'Email sent successfully'}))
        .setMimeType(ContentService.MimeType.JSON);
    } else {
      console.error('Failed to send email:', emailResult.error);
      return ContentService
        .createTextOutput(JSON.stringify({success: false, error: emailResult.error}))
        .setMimeType(ContentService.MimeType.JSON);
    }
    
  } catch (error) {
    console.error('Error in doPost:', error);
    return ContentService
      .createTextOutput(JSON.stringify({success: false, error: error.toString()}))
      .setMimeType(ContentService.MimeType.JSON);
  }
}

// =============================================================================
// EMAIL NOTIFICATION FUNCTIONS
// =============================================================================

function sendReviewNotification(data) {
  try {
    const soNumber = data.so_number;
    const metrologyComments = data.metrology_comments || 'No comments provided';
    const serverUrl = data.server_url || 'http://10.8.20.26:8086';
    const submittedAt = new Date().toLocaleString();
    
    // Create the email subject (following company style)
    const subject = `EasyTune Plus Review Required - SO ${soNumber} - Automated Email`;
    
    // Create simple plain text body (matching company style)
    const body = `EasyTune Plus results are ready for Systems Checkout review for the SO listed below.\n\n` +
                 `SO Number: ${soNumber}\n` +
                 `Submitted: ${submittedAt}\n` +
                 `Submitted by: Metrology Department\n\n` +
                 `Metrology Comments:\n${metrologyComments}\n\n` +
                 `Review Interface:\n${serverUrl}/?tab=supervisor\n\n` +
                 `Instructions:\n` +
                 `1. Click the link above to access the review system\n` +
                 `2. Navigate to the "Systems Checkout" tab if not already there\n` +
                 `3. Select SO ${soNumber} from the pending reviews list\n` +
                 `4. Review the stability analysis results and performance plots\n` +
                 `5. Submit your approval or rejection decision\n\n` +
                 `This is an automated notification from the EasyTune Plus Review System.`;
    
    // Get email recipients from the webhook data (passed from Flask)
    const supervisorEmail = data.supervisor_email || 'tbates@aerotech.com'; // fallback
    const supervisorCC = data.supervisor_cc || '';
    const supervisorBCC = data.supervisor_bcc || '';
    
    // Prepare email options
    const emailOptions = {
      to: supervisorEmail,
      subject: subject,
      body: body
    };
    
    // Add CC if provided
    if (supervisorCC && supervisorCC.trim()) {
      emailOptions.cc = supervisorCC;
    }
    
    // Add BCC if provided
    if (supervisorBCC && supervisorBCC.trim()) {
      emailOptions.bcc = supervisorBCC;
    }
    
    // Send the email using MailApp (matching company style)
    MailApp.sendEmail(emailOptions);
    
    return {success: true};
    
  } catch (error) {
    console.error('Error sending email:', error);
    return {success: false, error: error.toString()};
  }
}

// Simple test function (matching company style)
function testEmail() {
  const testData = {
    so_number: "123456",
    metrology_comments: "Test run completed successfully. All parameters within expected ranges.",
    server_url: "http://10.8.20.26:8086",
    submitted_at: new Date().toISOString()
  };
  
  const result = sendReviewNotification(testData);
  console.log('Test email result:', result);
}

