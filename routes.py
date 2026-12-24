import json
import os
from datetime import date

from flask import (abort, flash, jsonify, redirect, render_template,
                   request, url_for)
from flask_login import current_user, login_required, login_user, logout_user

try:
    import gemini_service
except ImportError:  # google-genai is not installed
    gemini_service = None

from app import db
from forms import (CareerGoalForm, CodingSolutionForm, EditProfileForm,
                   LoginForm, ProfileForm, RegistrationForm,
                   ResetPasswordForm, ResetPasswordRequestForm)
from degree_reco import BRANCH_OPTIONS, DEGREE_LABEL, user_degree
from models import (AiChatMessage, AptitudeQuestion, AptitudeTest,
                    AptitudeTestResult, CareerGoal, CareerPath, CodingProblem,
                    CodingSolution, Course, Enrollment, Profile, ProfileDegree,
                    ProfileExtra,
                    User)
from page_data import (aptitude_context, career_context, chat_context,
                       coding_context, course_skills, courses_context,
                       dashboard_context,
                       result_view, roadmaps_context, solve_context,
                       test_context)
from profile_pages import person, profile_context, save_photo
from skills import parse_skills, skill_suggestions
from utils import (canonical_skills, evaluate_code_solution, get_ai_advisor_response,
                   parse_json_string, safe_next_url,
                   send_reset_email, user_by_email)


def configure_routes(app):
    
    @app.route('/')
    def index():
        if current_user.is_authenticated:
            return redirect(url_for('dashboard'))
        stats = {'courses': Course.query.count(), 'careers': CareerPath.query.count(),
                 'problems': CodingProblem.query.count(), 'questions': AptitudeQuestion.query.count()}
        return render_template('index.html', title='Home', stats=stats)
    
    @app.route('/register', methods=['GET', 'POST'])
    def register():
        if current_user.is_authenticated:
            return redirect(url_for('dashboard'))
        
        form = RegistrationForm()
        if form.validate_on_submit():
            # Check if username or email already exists
            existing_user = User.query.filter_by(username=form.username.data).first()
            if existing_user:
                flash('Username already taken. Please choose a different one.', 'danger')
                return render_template('register.html', title='Register', form=form)
            
            existing_email = user_by_email(form.email.data)
            if existing_email:
                flash('Email already registered. Please use a different one or login.', 'danger')
                return render_template('register.html', title='Register', form=form)
            
            # Create new user
            user = User(
                username=form.username.data,
                email=form.email.data.strip().lower()
            )
            user.set_password(form.password.data)
            
            # Create empty profile
            profile = Profile(user=user)
            
            db.session.add(user)
            db.session.add(profile)
            db.session.commit()
            
            flash('Account created successfully! You can now log in.', 'success')
            return redirect(url_for('login'))
        
        return render_template('register.html', title='Register', form=form)
    
    @app.route('/login', methods=['GET', 'POST'])
    def login():
        if current_user.is_authenticated:
            return redirect(url_for('dashboard'))
        
        form = LoginForm()
        if form.validate_on_submit():
            user = user_by_email(form.email.data)
            
            if user and user.check_password(form.password.data):
                login_user(user, remember=form.remember.data)
                next_page = safe_next_url(request.args.get('next'))
                flash('Login successful!', 'success')
                return redirect(next_page) if next_page else redirect(url_for('dashboard'))
            else:
                flash('Login unsuccessful. Please check email and password.', 'danger')
        
        return render_template('login.html', title='Login', form=form)
    
    @app.route('/privacy')
    def privacy():
        return render_template('privacy.html', contact_email=os.environ.get('CONTACT_EMAIL', ''), operator_name=os.environ.get('OPERATOR_NAME', 'the Career Compass team'), last_updated='December 2026')
    
    @app.route('/terms')
    def terms():
        return render_template('terms.html', contact_email=os.environ.get('CONTACT_EMAIL', ''), operator_name=os.environ.get('OPERATOR_NAME', 'the Career Compass team'), last_updated='December 2026')
    
    @app.route('/logout', methods=['GET', 'POST'])
    def logout():
        logout_user()
        flash('You have been logged out.', 'info')
        return redirect(url_for('index'))
    
    def course_stats():
        statuses = [e.status for e in Enrollment.query.filter_by(user_id=current_user.id).all()]
        completed = statuses.count('Completed')
        return {'completed': completed, 'in_progress': len(statuses) - completed,
                'remaining': max(0, len(Course.query.all()) - len(statuses))}
    
    @app.route('/dashboard')
    @login_required
    def dashboard():
        return render_template('dashboard.html', **dashboard_context(current_user))
    
    @app.route('/goals')
    @login_required
    def goals():
        # Get user profile data
        profile = current_user.profile
        
        # Get career goals
        career_goals = CareerGoal.query.filter_by(user_id=current_user.id).all()
        
        # Get recent aptitude test results
        test_results = AptitudeTestResult.query.filter_by(user_id=current_user.id).order_by(AptitudeTestResult.completed_at.desc()).limit(3).all()
        
        # Get recent coding activities
        coding_solutions = CodingSolution.query.filter_by(user_id=current_user.id).order_by(CodingSolution.submitted_at.desc()).limit(3).all()
        
        
        return render_template(
            'goals.html', 
            course_stats=course_stats(),
            title='Dashboard',
            profile=profile,
            career_goals=career_goals,
            test_results=test_results,
            coding_solutions=coding_solutions
        )
    
    @app.route('/profile')
    @login_required
    def profile():
        return render_template('profile.html', **profile_context(current_user))
    
    @app.route('/profile/edit', methods=['GET', 'POST'])
    @login_required
    def edit_profile():
        form = EditProfileForm()
        extra = ProfileExtra.query.filter_by(user_id=current_user.id).first()
        if request.method == 'GET':
            me = person(current_user)
            for name in ('username', 'email', 'date_of_birth', 'academic_domain', 'specialization',
                         'hobbies', 'sports_achievements', 'extracurricular'):
                getattr(form, name).data = getattr(me, name)
            form.degree.data = user_degree(current_user)[0]
            form.skills.data = ', '.join(parse_skills(current_user.profile.skills if current_user.profile else ''))
        elif form.validate_on_submit():
            email = form.email.data.strip().lower()
            username = form.username.data.strip()
            taken = [u for u in (User.query.filter_by(username=username).first(),
                                 user_by_email(email))
                     if u and u.id != current_user.id]
            photo, error = save_photo()
            if taken:
                flash('That username or email is already in use.', 'danger')
            elif error:
                flash(error, 'danger')
            else:
                user = User.query.get(current_user.id)
                user.username, user.email = username, email
                user.dob, user.major = form.date_of_birth.data, form.academic_domain.data
                if not user.profile:
                    user.profile = Profile(user_id=user.id)
                user.profile.areas_of_interest = form.specialization.data
                user.profile.extracurricular_activities = form.extracurricular.data
                if photo:
                    user.profile.profile_picture = photo
                elif request.form.get('remove_photo') == '1':
                    user.profile.profile_picture = None
                user.profile.skills = ', '.join(parse_skills(form.skills.data))
                if extra is None:
                    extra = ProfileExtra(user_id=user.id)
                extra.hobbies = form.hobbies.data
                extra.sports_achievements = form.sports_achievements.data
                db.session.add(extra)
                choice = ProfileDegree.query.filter_by(user_id=user.id).first() or ProfileDegree(user_id=user.id)
                choice.degree = form.degree.data if form.degree.data in DEGREE_LABEL else None
                db.session.add(choice)
                db.session.commit()
                flash('Your profile has been updated!', 'success')
                return redirect(url_for('profile'))
        return render_template('edit_profile.html', form=form, me=person(current_user),
                               branch_options=BRANCH_OPTIONS, skill_options=skill_suggestions(),
                               selected_skills=parse_skills(form.skills.data))
    
    @app.route('/profile/details', methods=['GET', 'POST'])
    @login_required
    def profile_details():
        form = ProfileForm()
        
        if form.validate_on_submit():
            # Update user data
            current_user.first_name = form.first_name.data
            current_user.last_name = form.last_name.data
            current_user.dob = form.dob.data
            current_user.institution = form.institution.data
            current_user.major = form.major.data
            current_user.bio = form.bio.data
            
            # Update profile data
            if not current_user.profile:
                current_user.profile = Profile(user_id=current_user.id)
            
            # Update basic profile fields
            current_user.profile.gpa = form.gpa.data
            current_user.profile.credits_completed = form.credits_completed.data
            current_user.profile.graduation_year = form.graduation_year.data
            current_user.profile.skills = form.skills.data
            current_user.profile.achievements = form.achievements.data
            
            # Update additional profile info
            current_user.profile.areas_of_interest = form.areas_of_interest.data
            current_user.profile.career_objective = form.career_objective.data
            current_user.profile.extracurricular_activities = form.extracurricular_activities.data
            current_user.profile.certifications = form.certifications.data
            current_user.profile.secondary_education = form.secondary_education.data
            current_user.profile.higher_education = form.higher_education.data
            current_user.profile.languages_known = form.languages_known.data
            
            # Update social links
            current_user.profile.github_url = form.github_url.data
            current_user.profile.linkedin_url = form.linkedin_url.data
            current_user.profile.portfolio_url = form.portfolio_url.data
            current_user.profile.twitter_url = form.twitter_url.data
            current_user.profile.instagram_url = form.instagram_url.data
            
            db.session.commit()
            flash('Your profile has been updated!', 'success')
            return redirect(url_for('profile'))
        
        elif request.method == 'GET':
            # Populate form with existing data
            form.first_name.data = current_user.first_name
            form.last_name.data = current_user.last_name
            form.dob.data = current_user.dob
            form.institution.data = current_user.institution
            form.major.data = current_user.major
            form.bio.data = current_user.bio
            
            if current_user.profile:
                # Basic profile data
                form.gpa.data = current_user.profile.gpa
                form.credits_completed.data = current_user.profile.credits_completed
                form.graduation_year.data = current_user.profile.graduation_year
                form.skills.data = current_user.profile.skills
                form.achievements.data = current_user.profile.achievements
                
                # Additional profile data
                form.areas_of_interest.data = current_user.profile.areas_of_interest
                form.career_objective.data = current_user.profile.career_objective
                form.extracurricular_activities.data = current_user.profile.extracurricular_activities
                form.certifications.data = current_user.profile.certifications
                form.secondary_education.data = current_user.profile.secondary_education
                form.higher_education.data = current_user.profile.higher_education
                form.languages_known.data = current_user.profile.languages_known
                
                # Social links
                form.github_url.data = current_user.profile.github_url
                form.linkedin_url.data = current_user.profile.linkedin_url
                form.portfolio_url.data = current_user.profile.portfolio_url
                form.twitter_url.data = current_user.profile.twitter_url
                form.instagram_url.data = current_user.profile.instagram_url
        
        return render_template('profile_details.html', title='Profile', form=form)
    
    @app.route('/courses')
    @login_required
    def courses():
        return render_template('courses.html', **courses_context(current_user, request.args.get('skill', ''), request.args.get('domain', '')))
    
    @app.route('/courses/<int:course_id>/enroll', methods=['POST'])
    @login_required
    def toggle_enrollment(course_id):
        course = Course.query.get_or_404(course_id)
        enrollment = Enrollment.query.filter_by(user_id=current_user.id, course_id=course.id).first()
        if enrollment is None:
            db.session.add(Enrollment(user_id=current_user.id, course_id=course.id, status='In Progress'))
            flash(f'Enrolled in {course.title}.', 'success')
        elif request.form.get('action') == 'complete':
            enrollment.status = 'Completed'
            enrollment.completed_date = date.today()
            new_skills = [s for s in course_skills(course)
                          if s not in canonical_skills(current_user.profile.skills if current_user.profile else '')]
            if new_skills:
                if current_user.profile is None:
                    db.session.add(Profile(user_id=current_user.id, skills=''))
                    db.session.flush()
                profile = Profile.query.filter_by(user_id=current_user.id).first()
                profile.skills = ', '.join([x for x in (profile.skills or '').split(', ') if x] + new_skills)
                flash(f'{course.title} completed. Added to your skills: {", ".join(new_skills)}.', 'success')
            else:
                flash(f'{course.title} marked as completed.', 'success')
        elif request.form.get('action') == 'drop':
            db.session.delete(enrollment)
            flash(f'Dropped {course.title}.', 'info')
        db.session.commit()
        return redirect(url_for('courses'))
    
    @app.route('/career-goal/<int:goal_id>/progress', methods=['POST'])
    @login_required
    def update_goal_progress(goal_id):
        goal = CareerGoal.query.get_or_404(goal_id)
        if goal.user_id != current_user.id:
            return jsonify(error='Not allowed'), 403
        progress = (request.get_json(silent=True) or {}).get('progress')
        try:
            progress = int(progress)
        except (TypeError, ValueError):
            return jsonify(error='Invalid progress'), 400
        if not 0 <= progress <= 100:
            return jsonify(error='Invalid progress'), 400
        goal.progress = progress
        db.session.commit()
        return jsonify(progress=progress)
    
    @app.route('/developer-roadmaps')
    @login_required
    def developer_roadmaps():
        return render_template('developer_roadmaps.html', **roadmaps_context(current_user))
    
    @app.route('/career-paths')
    @login_required
    def career_paths():
        return render_template('career_paths.html', **career_context(current_user))
    
    @app.route('/career-goal/new', methods=['GET', 'POST'])
    @login_required
    def new_career_goal():
        form = CareerGoalForm()
        
        # Populate career path choices
        career_paths = CareerPath.query.all()
        form.career_path_id.choices = [(0, 'Custom Goal')] + [(path.id, path.name) for path in career_paths]
        
        if request.method == 'GET':
            form.career_path_id.data = request.args.get('path_id', 0, type=int)
        
        if form.validate_on_submit():
            career_goal = CareerGoal(
                user_id=current_user.id,
                custom_title=form.custom_title.data,
                description=form.description.data,
                target_date=form.target_date.data,
                progress=0  # Start at 0%
            )
            
            # Link to career path if selected
            if form.career_path_id.data > 0:
                career_goal.career_path_id = form.career_path_id.data
            
            db.session.add(career_goal)
            db.session.commit()
            
            flash('Career goal added successfully!', 'success')
            return redirect(url_for('goals'))
        
        return render_template('career_goal_form.html', title='New Career Goal', form=form,
                               paths=career_context(current_user)['career_paths'], is_update=False)
    
    @app.route('/career-goal/<int:goal_id>/update', methods=['GET', 'POST'])
    @login_required
    def update_career_goal(goal_id):
        career_goal = CareerGoal.query.get_or_404(goal_id)
        
        # Check if the goal belongs to the current user
        if career_goal.user_id != current_user.id:
            flash('You do not have permission to edit this goal.', 'danger')
            return redirect(url_for('dashboard'))
        
        form = CareerGoalForm()
        
        # Populate career path choices
        career_paths = CareerPath.query.all()
        form.career_path_id.choices = [(0, 'Custom Goal')] + [(path.id, path.name) for path in career_paths]
        
        if form.validate_on_submit():
            if form.career_path_id.data > 0:
                career_goal.career_path_id = form.career_path_id.data
            else:
                career_goal.career_path_id = None
                
            career_goal.custom_title = form.custom_title.data
            career_goal.description = form.description.data
            career_goal.target_date = form.target_date.data
            
            db.session.commit()
            flash('Career goal updated successfully!', 'success')
            return redirect(url_for('goals'))
        
        elif request.method == 'GET':
            form.career_path_id.data = career_goal.career_path_id or 0
            form.custom_title.data = career_goal.custom_title
            form.description.data = career_goal.description
            form.target_date.data = career_goal.target_date
        
        return render_template('career_goal_form.html', title='Update Career Goal', form=form,
                               paths=career_context(current_user)['career_paths'], is_update=True)
    
    @app.route('/coding-practice')
    @login_required
    def coding_practice():
        return render_template('coding_practice.html', **coding_context(current_user))
    
    @app.route('/problem/<int:problem_id>', methods=['GET', 'POST'])
    @login_required
    def view_problem(problem_id):
        problem = CodingProblem.query.get_or_404(problem_id)
        form = CodingSolutionForm()
        context = solve_context(problem, current_user)
        result, action = None, 'run'
        if request.method == 'POST':
            action = 'submit' if request.form.get('action') == 'submit' else 'run'
            code = request.form.get('code', '')
            language = request.form.get('language', 'python')
            outcome = evaluate_code_solution(problem, code, language)
            form.code.data, form.language.data = code, language
            result = result_view(outcome['status'], len(context['problem'].test_cases))
            if action == 'submit':
                db.session.add(CodingSolution(
                    user_id=current_user.id, problem_id=problem.id, language=language,
                    code=code, status=outcome['status'], runtime=outcome['runtime'],
                    memory_used=outcome['memory_used']))
                db.session.commit()
                context = solve_context(problem, current_user)
        else:
            form.code.data = context['starter_codes']['python']
        return render_template('code_editor.html', form=form, result=result, action=action, **context)
    
    @app.route('/aptitude-tests')
    @login_required
    def aptitude_tests():
        return render_template('aptitude_tests.html', **aptitude_context(current_user))
    
    @app.route('/aptitude/<test_type>')
    @login_required
    def take_aptitude_test(test_type):
        test = AptitudeTest.query.filter_by(category=test_type.title()).first()
        if test is None:
            abort(404)
        return render_template('test_taking.html', **test_context(test))
    
    @app.route('/take-test/<int:test_id>')
    @login_required
    def take_test(test_id):
        test = AptitudeTest.query.get_or_404(test_id)
        return redirect(url_for('take_aptitude_test', test_type=test.category.lower()))
    
    @app.route('/submit-test/<int:test_id>', methods=['POST'])
    @login_required
    def submit_test(test_id):
        test = AptitudeTest.query.get_or_404(test_id)
        questions = AptitudeQuestion.query.filter_by(test_id=test_id).all()
        
        # Process answers
        answers = {}
        score = 0
        
        for question in questions:
            selected_option = request.form.get(f'q{question.id}')
            try:
                answer_index = int(selected_option)
                options = json.loads(question.options)
            except (TypeError, ValueError):
                continue
            if 0 <= answer_index < len(options):
                answers[question.id] = answer_index
                if answer_index == question.correct_option:
                    score += 1
        
        # Calculate score percentage
        score_percentage = (score / len(questions)) * 100 if questions else 0
        
        # Save test result
        test_result = AptitudeTestResult(
            user_id=current_user.id,
            test_id=test_id,
            score=score,
            score_percentage=score_percentage,
            answers=json.dumps(answers),
            time_taken=max(0, request.form.get('time_taken', 0, type=int))
        )
        
        db.session.add(test_result)
        db.session.commit()
        
        flash(f'Test submitted! Your score: {score}/{len(questions)} ({score_percentage:.1f}%)', 'info')
        return redirect(url_for('test_results', result_id=test_result.id))
    
    @app.route('/test-results/<int:result_id>')
    @login_required
    def test_results(result_id):
        result = AptitudeTestResult.query.get_or_404(result_id)
        
        # Check if the result belongs to the current user
        if result.user_id != current_user.id:
            flash('You do not have permission to view these results.', 'danger')
            return redirect(url_for('aptitude_tests'))
        
        test = result.test
        questions = AptitudeQuestion.query.filter_by(test_id=test.id).all()
        
        # Parse answers
        answers = parse_json_string(result.answers)
        
        return render_template(
            'test_results.html',
            title='Test Results',
            result=result,
            test=test,
            questions=questions,
            answers=answers
        )
    
    def advisor_reply(message):
        """Ask Gemini if it is set up, otherwise use the built-in replies.
        Returns None when Gemini fails, so nothing is saved."""
        if gemini_service and gemini_service.client:
            profile = current_user.profile
            details = {
                "major": current_user.major,
                "skills": profile.skills if profile else None,
                "areas_of_interest": profile.areas_of_interest if profile else None,
                "graduation_year": profile.graduation_year if profile else None,
            }
            goals = [{"goal": g.career_path.name if g.career_path else g.custom_title,
                      "progress_percent": g.progress}
                     for g in CareerGoal.query.filter_by(user_id=current_user.id).all()]
            history = sorted(AiChatMessage.query.filter_by(user_id=current_user.id).all(),
                             key=lambda m: m.id)[-12:]
            reply = gemini_service.generate_advisor_response(
                user_message=message, profile=details,
                career_goals=goals, conversation_history=history)
            if reply == gemini_service.AI_UNAVAILABLE_MESSAGE:
                return None
        else:
            reply = get_ai_advisor_response(user_message=message, user_profile=current_user.profile)
        db.session.add(AiChatMessage(user_id=current_user.id, is_user=True, message=message))
        db.session.add(AiChatMessage(user_id=current_user.id, is_user=False, message=reply))
        db.session.commit()
        return reply
    
    @app.route('/api/chat', methods=['POST'])
    @login_required
    def api_chat():
        message = str((request.get_json(silent=True) or {}).get('message', '')).strip()
        if not message or len(message) > 2000:
            return jsonify(error='Enter a message of up to 2000 characters.'), 400
        reply = advisor_reply(message)
        if reply is None:
            return jsonify(error='Compass AI is temporarily unavailable. Please try again.'), 503
        return jsonify(response=reply)
    
    @app.route('/ai-advisor')
    @login_required
    def ai_advisor():
        return render_template('ai_advisor.html', **chat_context(current_user))
    
    @app.route('/reset-password-request', methods=['GET', 'POST'])
    def reset_password_request():
        if current_user.is_authenticated:
            return redirect(url_for('dashboard'))
        
        form = ResetPasswordRequestForm()
        if form.validate_on_submit():
            user = user_by_email(form.email.data)
            if user:
                token = user.get_reset_token()
                send_reset_email(user.email, url_for('reset_password', token=token, _external=True))
            else:
                # We don't reveal if an email exists in the system for security
                pass
            
            flash('If your email is registered, you will receive password reset instructions.', 'info')
            return redirect(url_for('login'))
            
        return render_template('reset_password_request.html', title='Reset Password', form=form)
    
    @app.route('/reset-password/<token>', methods=['GET', 'POST'])
    def reset_password(token):
        if current_user.is_authenticated:
            return redirect(url_for('dashboard'))
        
        user = User.verify_reset_token_static(token)
        if not user:
            flash('Invalid or expired reset token', 'warning')
            return redirect(url_for('reset_password_request'))
        
        form = ResetPasswordForm()
        if form.validate_on_submit():
            user.set_password(form.password.data)
            user.clear_reset_token()
            db.session.commit()
            flash('Your password has been updated! You can now login.', 'success')
            return redirect(url_for('login'))
            
        return render_template('reset_password.html', title='Reset Password', form=form)
    
