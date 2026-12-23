from ..models.student import Student

class Course:
    """Курс, хранящий зарегистрированных студентов"""

    def __init__(self) -> None:
        """Инициализирует пустой курс"""
        self._students = {}  # student_id: Student

    def add_student(self, student) -> None:
        """Регистрирует студента на курсе"""
        if student.student_id in self._students:
            raise ValueError("Студенты не могут повторяться")
        self._students[student.student_id] = student

    def get_student(self, student_id) -> Student:
        """Возвращает студента по идентификатору"""
        if student_id not in self._students:
            raise ValueError("Студент не найден")
        return self._students[student_id]

    def submit(self, submission) -> None:
        """Обрабатывает сдачу работы через курс"""
        student = self.get_student(submission.student_id)
        student.add_submission(submission)

    def top_students(self, limit: int = 3):
        """Возвращает топ-N студентов по среднему баллу"""
        sort_stud = sorted(self._students.values(), key=lambda x: x.average_score,
                           reverse=True)  # sorted создает новый список, не меняя исходный словарь
        return sort_stud[:limit]

    def __contains__(self, student_id) -> bool:
        """Проверяет, зарегистрирован ли студент на курсе"""
        return student_id in self._students

    def __len__(self) -> int:
        """Возвращает количество зарегистрированных студентов"""
        return len(self._students)

    def __iter__(self):
        """Возвращает итератор по студентам курса"""
        return iter(self._students.values())
