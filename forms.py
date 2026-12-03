import re
from flask_wtf import FlaskForm
from flask_wtf.file import FileField, FileAllowed
from wtforms import (
    BooleanField,
    DateField,
    HiddenField,
    PasswordField,
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import DataRequired, Email, EqualTo, Length, Regexp, ValidationError, Optional
from models import User
from datetime import date

# List of allowed image extensions
ALLOWED_IMAGES = ['jpg', 'jpeg', 'png', 'gif']

# SHARED PASSWORD STRENGTH RULES

def check_password_strength(value):

    value = value or ""

    errors = []

    if len(value) < 8:
        errors.append("at least 8 characters")

    if not re.search(r"[a-z]", value):
        errors.append("one lowercase letter")

    if not re.search(r"[A-Z]", value):
        errors.append("one uppercase letter")

    if not re.search(r"\d", value):
        errors.append("one number")

    if not re.search(r"[^A-Za-z0-9]", value):
        errors.append("one special character")

    if errors:

        raise ValidationError(
            "Password must contain "
            + ", ".join(errors)
            + "."
        )


# AUTHENTICATION FORMS

# REGISTRATION FORM
class RegistrationForm(FlaskForm):

    username = StringField(
        "Username",
        validators=[
            DataRequired(
                message="Please enter a username."
            ),
            Length(
                min=3,
                max=20,
                message="Username must be between 3 and 20 characters."
            ),
            Regexp(
                r"^[A-Za-z0-9_.-]+$",
                message="Username may contain only letters, numbers, dots, dashes and underscores."
            )
        ]
    )

    email = StringField(
        "Email",
        validators=[
            DataRequired(
                message="Please enter your email address."
            ),
            Email(
                message="Please enter a valid email address."
            )
        ]
    )

    password = PasswordField(
        "Password",
        validators=[
            DataRequired(
                message="Please enter a password."
            ),
            Length(
                min=8,
                message="Password must contain at least 8 characters."
            )
        ]
    )

    confirm_password = PasswordField(
        "Confirm Password",
        validators=[
            DataRequired(
                message="Please confirm your password."
            ),
            EqualTo(
                "password",
                message="Passwords do not match."
            )
        ]
    )

    accept_terms = BooleanField(
        "I agree to the Terms of Service and Privacy Policy",
        validators=[
            DataRequired(
                message="You must accept the Terms of Service and Privacy Policy to create an account."
            )
        ]
    )

    submit = SubmitField(
        "Create Account"
    )


    # USERNAME VALIDATION

    def validate_username(self, username):

        username_value = username.data.strip()

        user = User.query.filter_by(
            username=username_value
        ).first()

        if user:

            raise ValidationError(
                "Username is already taken. Please choose another one."
            )


    # NOTE: there is deliberately no "email already registered" check
    # here. Telling the visitor would reveal which addresses have an
    # account; the register route handles an existing email silently
    # (see routes.register).


    # PASSWORD SECURITY VALIDATION

    def validate_password(self, password):

        check_password_strength(password.data)


# LOGIN FORM
class LoginForm(FlaskForm):

    email = StringField(
        "Email",
        validators=[
            DataRequired(
                message="Please enter your email address."
            ),
            Email(
                message="Please enter a valid email address."
            )
        ]
    )

    password = PasswordField(
        "Password",
        validators=[
            DataRequired(
                message="Please enter your password."
            )
        ]
    )

    submit = SubmitField(
        "Login"
    )

# UPDATION PROFILE FORM
class UpdateProfileForm(FlaskForm):
    username = StringField('Username', validators=[DataRequired(), Length(min=3, max=20)])
    email = StringField('Email', validators=[DataRequired(), Email()])
    profile_photo = FileField('Update Profile Picture', validators=[FileAllowed(ALLOWED_IMAGES, 'Images only!')])
    date_of_birth = DateField('Date of Birth', format='%Y-%m-%d', validators=[Optional()])
    academic_domain = SelectField('Academic Domain', choices=[
        ('', 'Select Domain'),
        ('computer_science', 'Computer Science & Engineering'),
        ('electrical', 'Electrical Engineering'),
        ('mechanical', 'Mechanical Engineering'),
        ('civil', 'Civil Engineering'),
        ('electronics', 'Electronics & Communication'),
        ('chemical', 'Chemical Engineering'),
        ('biotech', 'Biotechnology'),
        ('aeronautical', 'Aeronautical Engineering'),
        ('other', 'Other')
    ])
    specialization = StringField('Specialization', validators=[Optional(), Length(max=120)])
    sports_achievements = TextAreaField('Sports Achievements', validators=[Optional(), Length(max=1000)])
    extracurricular = TextAreaField('Extracurricular Activities', validators=[Optional(), Length(max=1000)])
    hobbies = TextAreaField('Hobbies & Interests', validators=[Optional(), Length(max=1000)])
    submit = SubmitField('Update Profile')
    
    def validate_date_of_birth(self, date_of_birth):
        if date_of_birth.data:
            if date_of_birth.data > date.today():
                raise ValidationError('Date of birth cannot be in the future')


class SkillsForm(FlaskForm):
    programming = SelectField('Programming', choices=[
        (0, 'Not Proficient'), (1, 'Beginner'), (2, 'Intermediate'), 
        (3, 'Advanced'), (4, 'Expert'), (5, 'Master')
    ], coerce=int)
    data_structures = SelectField('Data Structures', choices=[
        (0, 'Not Proficient'), (1, 'Beginner'), (2, 'Intermediate'), 
        (3, 'Advanced'), (4, 'Expert'), (5, 'Master')
    ], coerce=int)
    algorithms = SelectField('Algorithms', choices=[
        (0, 'Not Proficient'), (1, 'Beginner'), (2, 'Intermediate'), 
        (3, 'Advanced'), (4, 'Expert'), (5, 'Master')
    ], coerce=int)
    database = SelectField('Databases', choices=[
        (0, 'Not Proficient'), (1, 'Beginner'), (2, 'Intermediate'), 
        (3, 'Advanced'), (4, 'Expert'), (5, 'Master')
    ], coerce=int)
    web_development = SelectField('Web Development', choices=[
        (0, 'Not Proficient'), (1, 'Beginner'), (2, 'Intermediate'), 
        (3, 'Advanced'), (4, 'Expert'), (5, 'Master')
    ], coerce=int)
    machine_learning = SelectField('Machine Learning', choices=[
        (0, 'Not Proficient'), (1, 'Beginner'), (2, 'Intermediate'), 
        (3, 'Advanced'), (4, 'Expert'), (5, 'Master')
    ], coerce=int)
    submit = SubmitField('Update Skills')


class ChatForm(FlaskForm):
    message = TextAreaField('Message', validators=[DataRequired(), Length(max=2000)])
    submit = SubmitField('Send')


# CODE SUBMISSION FORM
class CodeSubmissionForm(FlaskForm):

    language = SelectField(
        "Language",
        choices=[
            ("python", "Python"),
            ("javascript", "JavaScript"),
            ("java", "Java"),
            ("c", "C"),
        ],
        validators=[
            DataRequired(
                message="Please select a language."
            )
        ],
    )

    code = TextAreaField(
        "Your Code",
        validators=[
            DataRequired(
                message="Please enter your code."
            ),
            Length(
                max=12000,
                message="Code must be 12000 characters or fewer."
            ),
        ],
    )

    action = HiddenField(
        "Action",
        default="submit"
    )

    submit = SubmitField(
        "Submit Solution"
    )

# ACCOUNT FORMS

class ChangePasswordForm(FlaskForm):

    current_password = PasswordField(
        "Current password",
        validators=[DataRequired(message="Enter your current password.")]
    )

    new_password = PasswordField(
        "New password",
        validators=[DataRequired(message="Enter a new password.")]
    )

    confirm_new_password = PasswordField(
        "Confirm new password",
        validators=[
            DataRequired(message="Confirm your new password."),
            EqualTo("new_password", message="Passwords do not match.")
        ]
    )

    submit = SubmitField("Change password")

    def validate_new_password(self, field):

        check_password_strength(field.data)


class ChangePasswordOtpForm(FlaskForm):
    """Change the password when the current one is forgotten (email code)."""

    code = StringField(
        "Verification code",
        validators=[
            DataRequired(message="Enter the 6-digit code."),
            Length(max=16)
        ]
    )

    new_password = PasswordField(
        "New password",
        validators=[DataRequired(message="Enter a new password.")]
    )

    confirm_new_password = PasswordField(
        "Confirm new password",
        validators=[
            DataRequired(message="Confirm your new password."),
            EqualTo("new_password", message="Passwords do not match.")
        ]
    )

    submit = SubmitField("Change password")

    def validate_code(self, field):

        from otp import is_valid_format

        if not is_valid_format(field.data):

            raise ValidationError("Enter the 6-digit code from your email.")

    def validate_new_password(self, field):

        check_password_strength(field.data)


class DeleteAccountForm(FlaskForm):

    password = PasswordField(
        "Password",
        validators=[DataRequired(message="Enter your password.")]
    )

    confirmation = StringField(
        "Type DELETE to confirm",
        validators=[DataRequired(message="Type DELETE to confirm.")]
    )

    submit = SubmitField("Delete my account")

    def validate_confirmation(self, field):

        if (field.data or "").strip() != "DELETE":

            raise ValidationError("Type DELETE exactly to confirm.")


# PASSWORD RESET FORMS

class ForgotPasswordForm(FlaskForm):

    email = StringField(
        "Email",
        validators=[
            DataRequired(message="Please enter your email address."),
            Email(message="Please enter a valid email address.")
        ]
    )

    submit = SubmitField("Send code")


class ResetPasswordForm(FlaskForm):

    new_password = PasswordField(
        "New password",
        validators=[DataRequired(message="Enter a new password.")]
    )

    confirm_new_password = PasswordField(
        "Confirm new password",
        validators=[
            DataRequired(message="Confirm your new password."),
            EqualTo("new_password", message="Passwords do not match.")
        ]
    )

    submit = SubmitField("Reset password")

    def validate_new_password(self, field):

        check_password_strength(field.data)


class VerifyOtpForm(FlaskForm):

    code = StringField(
        "Verification code",
        validators=[
            DataRequired(message="Enter the 6-digit code."),
            Length(max=16)
        ]
    )

    submit = SubmitField("Verify code")

    def validate_code(self, field):

        from otp import is_valid_format

        if not is_valid_format(field.data):

            raise ValidationError("Enter the 6-digit code from your email.")
