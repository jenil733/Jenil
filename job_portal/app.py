from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_mysqldb import MySQL
from flask_bcrypt import Bcrypt
from werkzeug.utils import secure_filename 
import os

app = Flask(__name__)
app.secret_key = 'your_secret_key'
BASE_DIR = os.path.dirname(os.path.abspath(__file__))   # Get absolute path to project folder
UPLOAD_FOLDER = os.path.join(BASE_DIR, 'static', 'uploads')  # Upload folder absolute path
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
os.makedirs(UPLOAD_FOLDER, exist_ok=True) 

# MySQL Configuration
app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = '12345678'
app.config['MYSQL_DB'] = 'job_portal'
mysql = MySQL(app)
bcrypt = Bcrypt(app)

# File upload configuration
UPLOAD_FOLDER = 'static/uploads'
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
ALLOWED_EXTENSIONS = {'pdf'}
ALLOWED_EXTENSIONS = {'pdf'}

# Session timeout
app.config['PERMANENT_SESSION_LIFETIME'] = 1800  # 30 minutes

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.',1)[1].lower() in ALLOWED_EXTENSIONS

# ----------------- Routes -----------------

@app.route('/')
def home():
    return redirect(url_for('login'))

# ----------------- Registration -----------------
@app.route('/register', methods=['GET','POST'])
def register():
    if request.method == 'POST':
        name = request.form['name']
        email = request.form['email']
        password = request.form['password']
        role = request.form['role']

        hashed = bcrypt.generate_password_hash(password).decode('utf-8')
        cursor = mysql.connection.cursor()
        cursor.execute(
            "INSERT INTO users(name,email,password,role) VALUES(%s,%s,%s,%s)",
            (name,email,hashed,role)
        )
        mysql.connection.commit()
        cursor.close()
        flash("Registration successful! Please login.", "success")
        return redirect(url_for('login'))
    return render_template('register.html')

# ----------------- Login -----------------
@app.route('/login', methods=['GET','POST'])
def login():
    if request.method=='POST':
        email = request.form['email']
        password = request.form['password']

        cursor = mysql.connection.cursor()
        cursor.execute("SELECT * FROM users WHERE email=%s", (email,))
        user = cursor.fetchone()
        cursor.close()

        if user and bcrypt.check_password_hash(user[3], password):
            session['user_id'] = user[0]
            session['role'] = user[4]
            session['name'] = user[1]
            return redirect(url_for('dashboard'))
        flash("Invalid credentials", "danger")
    return render_template('login.html')

# ----------------- Dashboard -----------------
@app.route('/dashboard')
def dashboard():
    if 'role' not in session:
        return redirect(url_for('login'))

    role = session['role']
    cursor = mysql.connection.cursor()

    if role=='job_seeker':
        keyword = request.args.get('keyword')
        if keyword:
            cursor.execute(
                "SELECT * FROM jobs WHERE title LIKE %s OR description LIKE %s",
                ('%'+keyword+'%','%'+keyword+'%')
            )
        else:
            cursor.execute("SELECT * FROM jobs")
        jobs = cursor.fetchall()
        return render_template('dashboard_job_seeker.html', jobs=jobs)

    elif role=='recruiter':
        cursor.execute("SELECT * FROM jobs WHERE recruiter_id=%s", (session['user_id'],))
        jobs = cursor.fetchall()
        return render_template('dashboard_recruiter.html', jobs=jobs)

    elif role=='admin':
        cursor.execute("SELECT * FROM users")
        users = cursor.fetchall()
        cursor.execute("SELECT COUNT(*) FROM jobs")
        total_jobs = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM applications")
        total_applications = cursor.fetchone()[0]
        return render_template('dashboard_admin.html', users=users, total_jobs=total_jobs, total_applications=total_applications)

# ----------------- Post Job -----------------
@app.route('/post_job', methods=['GET','POST'])
def post_job():
    if request.method=='POST':
        title = request.form['title']
        description = request.form['description']
        cursor = mysql.connection.cursor()
        cursor.execute(
            "INSERT INTO jobs(title,description,recruiter_id) VALUES(%s,%s,%s)",
            (title,description,session['user_id'])
        )
        mysql.connection.commit()
        cursor.close()
        flash("Job posted successfully", "success")
        return redirect(url_for('dashboard'))
    return render_template('post_job.html')

# ----------------- Apply Job -----------------
@app.route('/apply_job/<int:job_id>', methods=['GET','POST'])
def apply_job(job_id):
    if request.method=='POST':
        if 'resume' not in request.files:
            flash("No file selected", "danger")
            return redirect(request.url)
        file = request.files['resume']
        if file.filename=='' or not allowed_file(file.filename):
            flash("Invalid file. Only PDFs allowed", "danger")
            return redirect(request.url)
        filename = file.filename
        file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
        cursor = mysql.connection.cursor()
        cursor.execute(
            "INSERT INTO applications(job_id,user_id,resume) VALUES(%s,%s,%s)",
            (job_id, session['user_id'], filename)
        )
        mysql.connection.commit()
        cursor.close()
        flash("Applied successfully", "success")
        return redirect(url_for('dashboard'))
    return render_template('apply_job.html', job_id=job_id)

# ----------------- View Applications (Recruiter) -----------------
@app.route('/view_applications/<int:job_id>')
def view_applications(job_id):
    cursor = mysql.connection.cursor()
    cursor.execute("""
        SELECT a.id, u.name, u.email, a.resume, a.status
        FROM applications a
        JOIN users u ON a.user_id = u.id
        WHERE a.job_id=%s
    """, (job_id,))
    applications = cursor.fetchall()
    cursor.close()
    return render_template('view_applications.html', applications=applications, job_id=job_id)

# ----------------- Update Application Status -----------------
@app.route('/update_application/<int:app_id>/<string:status>')
def update_application(app_id,status):
    cursor = mysql.connection.cursor()
    cursor.execute("UPDATE applications SET status=%s WHERE id=%s",(status,app_id))
    mysql.connection.commit()
    cursor.close()
    flash(f"Application status updated to {status}", "success")
    return redirect(request.referrer)

# ----------------- Logout -----------------
@app.route('/logout')
def logout():
    session.clear()
    flash("Logged out", "info")
    return redirect(url_for('login'))

# ----------------- Run App -----------------
if __name__=="__main__":
    app.run(debug=True)
