# 📧 Email Notification Setup Guide

This guide will help you set up automated email notifications for the EasyTune Plus departmental workflow.

## 🎯 Overview

When Metrology submits SO results for review, an email will automatically be sent to the Systems Checkout Supervisor with:
- SO number and details
- Metrology comments
- Direct link to review the results
- Professional formatting

## 📋 Step-by-Step Setup

### Step 1: Create Google Apps Script Project

1. **Go to Google Apps Script**: https://script.google.com
2. **Sign in** with your Google account (use your company Google account)
3. **Click "New Project"**
4. **Replace the default code** with the contents of `google_apps_script_email.js`

### Step 2: Configure the Script

In the Google Apps Script editor, update this constant at the top:

```javascript
const SUPERVISOR_EMAIL = "your.supervisor@company.com"; // UPDATE THIS
```

*Note: The server URL is automatically passed from the Flask app, so no need to configure it in the script.*

### Step 3: Deploy as Web App

1. **Click "Deploy" > "New deployment"**
2. **Choose type**: "Web app"
3. **Configuration**:
   - Execute as: **Me**
   - Who has access: **Anyone** (this allows your Flask app to call it)
4. **Click "Deploy"**
5. **Copy the Web app URL** (it will look like: `https://script.google.com/macros/s/ABC123.../exec`)

### Step 4: Update Flask Configuration

1. **Open `config.py`** in your Flask project
2. **Update these settings**:

```python
EMAIL_NOTIFICATIONS_ENABLED = True
GOOGLE_APPS_SCRIPT_WEBHOOK_URL = "https://script.google.com/macros/s/YOUR_SCRIPT_ID/exec"
SUPERVISOR_EMAIL = "your.supervisor@company.com"
```

### Step 5: Test the Email System

1. **In Google Apps Script**, click the "testEmail" function and run it
2. **Check the supervisor's email** for a test notification
3. **In your Flask app**, submit a test SO from the Metrology tab
4. **Verify the email is sent** when the submission is successful

## 🔧 Troubleshooting

### Common Issues:

**1. "Script not authorized"**
- Go back to Google Apps Script
- Click "Review permissions" and authorize the script
- Re-deploy if necessary

**2. "Email not received"**
- Check spam/junk folder
- Verify the SUPERVISOR_EMAIL is correct
- Check Google Apps Script execution log for errors

**3. "Webhook timeout"**
- The Google Apps Script may be taking too long
- Check the script execution log in Google Apps Script
- Increase the timeout in Flask if needed

**4. "Permission denied"**
- Make sure the deployment is set to "Anyone" can access
- The script must execute as "Me" (your account)

## 📧 Email Template Preview

The email will include (following your company's plain text style):
- **Clear subject line** with SO number
- **SO number** and submission details
- **Metrology comments** 
- **Direct link** to the Systems Checkout review interface
- **Step-by-step instructions** for the supervisor
- **Professional, simple formatting** matching your existing automated emails

## 🔐 Security Notes

- The Google Apps Script runs under your Google account
- Only the webhook URL is exposed (no sensitive data)
- Email content is generated server-side for security
- No authentication tokens are stored in the Flask app

## 📝 Customization Options

### Change Email Template:
Edit the `createEmailTemplate()` function in the Google Apps Script

### Add More Recipients:
Modify the `sendReviewNotification()` function to send to multiple emails

### Custom Email Triggers:
Add more webhook calls in Flask for different events

## 🚀 Advanced Features

### Email Delivery Confirmation:
The Google Apps Script returns success/failure status to Flask

### Error Logging:
Failed email attempts are logged in both systems

### Graceful Fallback:
The system continues working even if email fails

---

## 📞 Support

If you encounter issues:
1. Check Google Apps Script execution logs
2. Check Flask server console output
3. Verify all configuration values are correct
4. Test with the built-in test functions

**Ready to go!** Once configured, your departmental workflow will automatically notify supervisors of new reviews! 🎉
