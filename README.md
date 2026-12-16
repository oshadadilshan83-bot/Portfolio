# Oshada Dilshan Wedagedara | Professional Portfolio

I built this portfolio for **TICT2252 – System Analysis & Design** at the University of Vavuniya. It introduces my work as an ICT undergraduate interested in UI/UX design, web development and cloud computing.

## Selected work

- **MediaDownloadX** – My full-stack project for media conversion and creative resource discovery.
- **Figma designs** – Previews and design links for VELORA, Groovio and GameVault.
- **Smart Classroom Automation & Safety System** – Our IoT team project, with a prototype image, circuit diagram, demo video, award certificate and Arduino code.
- **Student Health & BMI Analytics System** – Our C# Windows Forms and SQL Server group project for managing student measurement records.

The site also covers my education, skills, activities and certifications. Visitors can [download my CV](public/cv.pdf) or connect through [LinkedIn](https://www.linkedin.com/in/oshada-dilshan-wedagedara-74ba08369) and [GitHub](https://github.com/oshadadilshan83-bot).

## Run locally

The page uses HTML, CSS and JavaScript in `public/oshada.html`. The Flask server in `app.py` serves the page and `public/cv.pdf` and handles the contact form.

With Python 3 installed, open a terminal in the folder containing `app.py` and run:

```sh
python -m pip install -r requirements.txt
python app.py
```

Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/). You can browse the site without configuring email.

## Contact form

The form sends messages to `POST /api/contact` using Gmail SMTP. Set `GMAIL_ADDRESS` and `GMAIL_APP_PASSWORD` in a private local `.env` file or in the hosting provider's environment settings. Set `CONTACT_TO` only if messages should go to a different inbox. Restart the server after configuration.

Never commit `.env` or passwords. A static host alone cannot run the Flask contact endpoint.

## Deployment

Import the repository root into Vercel as a Flask project. Keep the HTML and CV in `public/` so Vercel serves both files directly. Configure the email variables in the project settings before deploying. Test the CV link and a contact submission on the live site.
