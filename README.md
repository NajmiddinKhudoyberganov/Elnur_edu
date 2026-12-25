Admin panel for a Learning Center built with Django

<img width="1847" height="898" alt="screenshot" src="https://github.com/user-attachments/assets/b3ddfef0-be0a-4ebd-8aba-7b40040a14c1" />

First get the repo on your machine:

```
$ git clone https://github.com/NajmiddinKhudoyberganov/Elnur_edu.git
$ cd Elnur_edu
```

Then install requirements:

```
$ pip install -r requirements.txt
```

Create a `.env` file in the project folder, replace `REPLACE_ME` with your own secret key:

```
SECRET_KEY=REPLACE_ME
DEBUG=1
```

Apply the migrations and create an admin user:

```
$ python manage.py migrate
$ python manage.py createsuperuser
```

Finally, run the server 🎉

```
$ python or python3 manage.py runserver
```

The site opens at http://127.0.0.1:8000. Admin panel: `/admin/`
