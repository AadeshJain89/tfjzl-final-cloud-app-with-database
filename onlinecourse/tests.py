from datetime import date

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Choice, Course, Enrollment, Lesson, Question, Submission


class QuestionModelTests(TestCase):
    def setUp(self):
        self.course = Course.objects.create(
            name="Learning Django",
            description="Django web framework",
            pub_date=date.today(),
        )
        self.single_q = Question.objects.create(
            course=self.course,
            question_text="Is Django a Python framework",
            grade=100,
        )
        self.yes_choice = Choice.objects.create(
            question=self.single_q,
            choice_text="Yes",
            is_correct=True,
        )
        self.no_choice = Choice.objects.create(
            question=self.single_q,
            choice_text="No",
            is_correct=False,
        )

        self.multi_q = Question.objects.create(
            course=self.course,
            question_text="What is Django View?",
            grade=50,
        )
        self.multi_c1 = Choice.objects.create(
            question=self.multi_q,
            choice_text="Class-based view",
            is_correct=True,
        )
        self.multi_c2 = Choice.objects.create(
            question=self.multi_q,
            choice_text="Function-based view",
            is_correct=True,
        )
        self.multi_wrong = Choice.objects.create(
            question=self.multi_q,
            choice_text="Database table",
            is_correct=False,
        )

    def test_single_correct_choice_scores_true(self):
        self.assertTrue(self.single_q.is_get_score([self.yes_choice.id]))

    def test_model_string_values(self):
        self.assertEqual(str(self.single_q), "Is Django a Python framework")
        self.assertEqual(str(self.yes_choice), "Yes")

    def test_incorrect_choice_scores_false(self):
        self.assertFalse(self.single_q.is_get_score([self.no_choice.id]))

    def test_correct_plus_incorrect_choice_scores_false(self):
        self.assertFalse(
            self.single_q.is_get_score([self.yes_choice.id, self.no_choice.id])
        )

    def test_empty_selection_scores_false(self):
        self.assertFalse(self.single_q.is_get_score([]))

    def test_multi_correct_requires_all_correct_and_no_incorrect(self):
        self.assertFalse(self.multi_q.is_get_score([self.multi_c1.id]))
        self.assertTrue(
            self.multi_q.is_get_score([self.multi_c1.id, self.multi_c2.id])
        )
        self.assertFalse(
            self.multi_q.is_get_score(
                [self.multi_c1.id, self.multi_c2.id, self.multi_wrong.id]
            )
        )


class ExamFlowTests(TestCase):
    def setUp(self):
        self.learner = User.objects.create_user(username="learner1")
        self.other_learner = User.objects.create_user(username="learner2")
        self.unenrolled_user = User.objects.create_user(username="outsider")

        self.course = Course.objects.create(
            name="Learning Django",
            description="Django is an extremely popular and fully featured server-side web framework, written in Python",
            pub_date=date.today(),
        )
        self.lesson = Lesson.objects.create(
            course=self.course,
            title="What is Django",
            order=0,
            content="Django is a high-level Python web framework.",
        )
        self.question = Question.objects.create(
            course=self.course,
            question_text="Is Django a Python framework",
            grade=100,
        )
        self.yes_choice = Choice.objects.create(
            question=self.question,
            choice_text="Yes",
            is_correct=True,
        )
        self.no_choice = Choice.objects.create(
            question=self.question,
            choice_text="No",
            is_correct=False,
        )

        self.other_course = Course.objects.create(
            name="Other Course",
            description="Another course",
            pub_date=date.today(),
        )
        self.other_question = Question.objects.create(
            course=self.other_course,
            question_text="Other question?",
            grade=100,
        )
        self.other_choice = Choice.objects.create(
            question=self.other_question,
            choice_text="Other Yes",
            is_correct=True,
        )

        self.enrollment = Enrollment.objects.create(
            user=self.learner, course=self.course, mode="honor"
        )
        self.other_enrollment = Enrollment.objects.create(
            user=self.other_learner, course=self.course, mode="honor"
        )

    def test_submission_has_readable_string(self):
        submission = Submission.objects.create(enrollment=self.enrollment)
        self.assertEqual(str(submission), "learner1's submission for Learning Django")

    def test_course_detail_hides_exam_from_anonymous_user(self):
        response = self.client.get(
            reverse("onlinecourse:course_details", args=(self.course.id,))
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Learning Django")
        self.assertContains(response, "What is Django")
        self.assertNotContains(response, "Take Exam")
        self.assertNotContains(response, 'id="questionform"')

    def test_course_detail_shows_exam_to_authenticated_user(self):
        self.client.force_login(self.learner)
        response = self.client.get(
            reverse("onlinecourse:course_details", args=(self.course.id,))
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Take Exam")
        self.assertContains(response, 'id="questionform"')
        self.assertContains(response, f'name="choice_{self.yes_choice.id}"')
        self.assertContains(
            response, reverse("onlinecourse:submit", args=(self.course.id,))
        )

    def test_submit_requires_authentication(self):
        response = self.client.post(
            reverse("onlinecourse:submit", args=(self.course.id,)),
            {f"choice_{self.yes_choice.id}": str(self.yes_choice.id)},
        )
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Submission.objects.count(), 0)

    def test_submit_rejects_get_method(self):
        self.client.force_login(self.learner)
        response = self.client.get(
            reverse("onlinecourse:submit", args=(self.course.id,))
        )
        self.assertEqual(response.status_code, 405)

    def test_submit_requires_enrollment(self):
        self.client.force_login(self.unenrolled_user)
        response = self.client.post(
            reverse("onlinecourse:submit", args=(self.course.id,)),
            {f"choice_{self.yes_choice.id}": str(self.yes_choice.id)},
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(Submission.objects.count(), 0)

    def test_submit_missing_course_returns_404(self):
        self.client.force_login(self.learner)
        response = self.client.post(
            reverse("onlinecourse:submit", args=(99999,)), {}
        )
        self.assertEqual(response.status_code, 404)

    def test_submit_correct_answer_and_render_passing_result(self):
        self.client.force_login(self.learner)
        response = self.client.post(
            reverse("onlinecourse:submit", args=(self.course.id,)),
            {f"choice_{self.yes_choice.id}": str(self.yes_choice.id)},
        )
        self.assertEqual(Submission.objects.count(), 1)
        submission = Submission.objects.first()
        expected_url = reverse(
            "onlinecourse:show_exam_result", args=(self.course.id, submission.id)
        )
        self.assertRedirects(response, expected_url)

        result_page = self.client.get(expected_url)
        self.assertEqual(result_page.status_code, 200)
        self.assertContains(result_page, "Congratulations")
        self.assertContains(result_page, "100 / 100")
        self.assertContains(result_page, "Is Django a Python framework")
        self.assertContains(result_page, "Correct answer (Selected): Yes")

    def test_submit_incorrect_answer_and_render_failing_result(self):
        self.client.force_login(self.learner)
        response = self.client.post(
            reverse("onlinecourse:submit", args=(self.course.id,)),
            {f"choice_{self.no_choice.id}": str(self.no_choice.id)},
        )
        submission = Submission.objects.first()
        expected_url = reverse(
            "onlinecourse:show_exam_result", args=(self.course.id, submission.id)
        )
        self.assertRedirects(response, expected_url)

        result_page = self.client.get(expected_url)
        self.assertEqual(result_page.status_code, 200)
        self.assertContains(result_page, "Failed")
        self.assertContains(result_page, "0 / 100")
        self.assertContains(result_page, "Incorrect answer (Selected): No")
        self.assertContains(result_page, "Not selected (Correct answer): Yes")
        self.assertContains(result_page, "Re-test")

    def test_submit_ignores_invalid_and_cross_course_choice_ids(self):
        self.client.force_login(self.learner)
        response = self.client.post(
            reverse("onlinecourse:submit", args=(self.course.id,)),
            {
                "choice_bad": "not-an-int",
                "choice_missing": "999999",
                f"choice_{self.other_choice.id}": str(self.other_choice.id),
                f"choice_{self.yes_choice.id}": str(self.yes_choice.id),
            },
        )
        submission = Submission.objects.first()
        self.assertEqual(list(submission.choices.all()), [self.yes_choice])
        self.assertEqual(response.status_code, 302)

    def test_result_access_control_prevents_leaking_other_learner_submission(self):
        submission = Submission.objects.create(enrollment=self.enrollment)
        submission.choices.add(self.yes_choice)
        url = reverse(
            "onlinecourse:show_exam_result", args=(self.course.id, submission.id)
        )

        # Unauthenticated user redirected to login
        anon_resp = self.client.get(url)
        self.assertEqual(anon_resp.status_code, 302)

        # Another learner enrolled in the same course gets 403
        self.client.force_login(self.other_learner)
        other_resp = self.client.get(url)
        self.assertEqual(other_resp.status_code, 403)

        # Mismatched course_id gets 404
        self.client.force_login(self.learner)
        mismatch_resp = self.client.get(
            reverse(
                "onlinecourse:show_exam_result",
                args=(self.other_course.id, submission.id),
            )
        )
        self.assertEqual(mismatch_resp.status_code, 404)
