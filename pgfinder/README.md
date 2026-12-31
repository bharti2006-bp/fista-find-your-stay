# FiSta (Find Your Stay) (Flask + SQLite)

Windows: start.bat par double-click karein (Python zaroori hai).

Ya haath se:

1. Python 3 install karein.
2. pip install -r requirements.txt
3. python app.py
4. Browser mein http://127.0.0.1:5000 kholein.

Database (pgfinder.db) pehli baar chalane par apne aap banta hai.

## Admin banana
Website par sign up karein, phir make-admin.bat chalayein (ya: python -m flask --app app make-admin aapki@email.com). Phir log out karke dobara log in karein.

## Live hosting (PythonAnywhere, free)
1. pythonanywhere.com par free account banayein.
2. Files tab mein zip upload karein. Consoles > Bash mein: unzip fista.zip
3. Web tab > Add a new web app > Manual configuration > Python version chunein.
4. Bash mein (wahi Python version): pip3.X install --user flask   (X ki jagah version)
5. Web tab par WSGI configuration file kholein, sab hata kar likhein:
       import sys
       sys.path.insert(0, "/home/USERNAME/pgfinder")
       from app import app as application
6. Reload dabayein. Site: USERNAME.pythonanywhere.com
7. Admin ke liye Bash mein: cd pgfinder && python3.X -m flask --app app make-admin aapki@email.com

Free web app 1 mahine mein expire hota hai; Web tab se extend karte rahein.
