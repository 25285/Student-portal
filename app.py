from flask import Flask, request, jsonify, send_from_directory
import pandas as pd
import smtplib
import random
import os

app = Flask(__name__, static_url_path='', static_folder='.')

# --- CONFIGURATION ---
SENDER_EMAIL = os.getenv('BREVO_SENDER_EMAIL', 'noreply@yourapp.com')
BREVO_API_KEY = os.getenv('BREVO_API_KEY', 'your-brevo-api-key')  # Brevo SMTP Key

# TEMPORARY STORAGE FOR OTPS
otp_storage = {} 

@app.route('/')
def home():
    # Serves the Login Page
    return send_from_directory('.', 'index.html')

@app.route('/send-otp', methods=['POST'])
def send_otp():
    data = request.json
    roll_input = str(data.get('rollNumber')).strip()
    email_input = str(data.get('email')).strip().lower()

    if not os.path.exists('students.csv'):
        return jsonify({"success": False, "message": "Database not found."}), 500

    # Read Database
    try:
        df = pd.read_csv('students.csv')
        # Ensure data is treated as strings
        df['roll'] = df['roll'].astype(str).str.strip()
        df['email'] = df['email'].astype(str).str.strip().str.lower()
    except Exception as e:
        return jsonify({"success": False, "message": f"CSV Error: {str(e)}"}), 500

    # Validate User
    student = df[df['roll'] == roll_input]

    if student.empty:
        return jsonify({"success": False, "message": "Roll Number not found."}), 404
    
    registered_email = student.iloc[0]['email']
    if registered_email != email_input:
         return jsonify({"success": False, "message": "Email does not match our records."}), 401

    # Generate OTP
    otp = random.randint(1000, 9999)
    otp_storage[roll_input] = otp 
    
    try:
        server = smtplib.SMTP('smtp-relay.brevo.com', 587)
        server.starttls()
server.login(SENDER_EMAIL, BREVO_API_KEY)
        
        msg = f"Subject: Login OTP\n\nYour code is: {otp}"
        server.sendmail(SENDER_EMAIL, registered_email, msg)
        server.quit()
        
        return jsonify({"success": True, "message": "OTP sent!"})
        
    except Exception as e:
        return jsonify({"success": False, "message": str(e)}), 500

@app.route('/verify-otp', methods=['POST'])
def verify_otp():
    data = request.json
    roll_input = str(data.get('rollNumber')).strip()
    user_otp = int(data.get('otp'))

    # Check if OTP matches
    if roll_input in otp_storage:
        correct_otp = otp_storage[roll_input]
        
        if user_otp == correct_otp:
            # --- FETCH USER DETAILS ---
            try:
                df = pd.read_csv('students.csv')
                df['roll'] = df['roll'].astype(str).str.strip()
                # Get the row for this student
                student_data = df[df['roll'] == roll_input].iloc[0]
                
                # Create the data packet
                user_details = {
                    "name": str(student_data['name']),
                    "roll": str(student_data['roll']),
                    "branch": str(student_data['branch']),
                    "year": str(student_data['year'])
                }
                
                # Clear OTP
                del otp_storage[roll_input] 
                
                # Send Success + Data
                return jsonify({"success": True, "message": "Login Successful!", "user": user_details})
            
            except Exception as e:
                return jsonify({"success": False, "message": f"Data Error: {str(e)}"}), 500
        else:
            return jsonify({"success": False, "message": "Invalid OTP. Please try again."})
    else:
        return jsonify({"success": False, "message": "Session expired. Please request a new OTP."})

if __name__ == '__main__':

    app.run(debug=True)
