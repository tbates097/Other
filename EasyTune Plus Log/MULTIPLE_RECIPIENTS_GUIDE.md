# 📧 Multiple Email Recipients Configuration Guide

This guide shows you how to configure multiple email recipients for EasyTune Plus notifications.

## 🎯 **Current Configuration (CC/BCC Method)**

Your `config.py` now supports multiple recipients with proper email etiquette:

```python
# Systems Checkout email recipients
SUPERVISOR_EMAIL = "tbates@aerotech.com"  # Primary recipient
SUPERVISOR_CC = "supervisor2@aerotech.com, manager@aerotech.com"  # CC recipients (optional)
SUPERVISOR_BCC = ""  # BCC recipients (optional, for silent copies)
```

## 📝 **Configuration Options**

### **Option 1: Primary + CC Recipients (Recommended)**
```python
SUPERVISOR_EMAIL = "primary.supervisor@aerotech.com"
SUPERVISOR_CC = "backup.supervisor@aerotech.com, manager@aerotech.com"
SUPERVISOR_BCC = ""
```

**Result**: Primary supervisor gets the email, others are CC'd and can see each other.

### **Option 2: Primary + BCC Recipients (Silent)**
```python
SUPERVISOR_EMAIL = "primary.supervisor@aerotech.com"
SUPERVISOR_CC = ""
SUPERVISOR_BCC = "backup.supervisor@aerotech.com, manager@aerotech.com"
```

**Result**: Primary supervisor gets the email, others get copies but can't see each other.

### **Option 3: Primary Only**
```python
SUPERVISOR_EMAIL = "primary.supervisor@aerotech.com"
SUPERVISOR_CC = ""
SUPERVISOR_BCC = ""
```

**Result**: Only one person gets the email.

### **Option 4: Multiple Primary Recipients**
```python
SUPERVISOR_EMAIL = "supervisor1@aerotech.com, supervisor2@aerotech.com"
SUPERVISOR_CC = ""
SUPERVISOR_BCC = ""
```

**Result**: Multiple people get the email as primary recipients.

## ⚙️ **How to Update**

1. **Edit `config.py`** with your desired email addresses
2. **Update Google Apps Script** (already done - it will automatically use the new settings)
3. **Restart Flask server** to apply changes
4. **Test with a sample SO submission**

## 🧪 **Testing**

1. **Submit a test SO** from Metrology tab
2. **Check all recipients** receive the email
3. **Verify CC/BCC behavior** matches your expectations

## 📋 **Email Behavior**

- **TO**: Primary recipient(s) - clearly responsible for action
- **CC**: "Carbon Copy" - kept in the loop, can see other recipients
- **BCC**: "Blind Carbon Copy" - gets copy but others can't see them

## 💡 **Best Practices**

### **For Small Teams (2-3 people)**:
```python
SUPERVISOR_EMAIL = "lead.supervisor@aerotech.com, backup.supervisor@aerotech.com"
SUPERVISOR_CC = ""
SUPERVISOR_BCC = ""
```

### **For Hierarchical Notifications**:
```python
SUPERVISOR_EMAIL = "systems.checkout@aerotech.com"  # Person who does the work
SUPERVISOR_CC = "manager@aerotech.com"              # Manager who needs to know
SUPERVISOR_BCC = "quality@aerotech.com"             # QA tracking (silent)
```

### **For Department-Wide Awareness**:
```python
SUPERVISOR_EMAIL = "systems.checkout@aerotech.com"
SUPERVISOR_CC = "systems-team@aerotech.com"         # Whole team sees it
SUPERVISOR_BCC = ""
```

## 🔧 **Current Setup**

Your current configuration sends emails to:
- **Primary**: tbates@aerotech.com
- **CC**: supervisor2@aerotech.com, manager@aerotech.com
- **BCC**: (none)

**Ready to customize for your team!** 🎯
