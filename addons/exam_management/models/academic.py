from odoo import fields, models

LEVELS = [('1', '1re année'), ('2', '2e année'), ('3', '3e année')]
SEMESTERS = [('s1', 'Semestre 1'), ('s2', 'Semestre 2')]


class ExamProgram(models.Model):
    _name = 'exam.program'
    _description = 'Filière'

    name = fields.Char(string='Filière', required=True)
    code = fields.Char(string='Code', required=True)

    _code_unique = models.Constraint('unique(code)', 'Ce code de filière existe déjà.')


class ExamGroup(models.Model):
    _name = 'exam.group'
    _description = "Groupe d'étudiants"

    name = fields.Char(string='Groupe', required=True)
    program_id = fields.Many2one('exam.program', string='Filière', required=True, ondelete='restrict')
    level = fields.Selection(LEVELS, string='Niveau', required=True)
    student_count = fields.Integer(string='Effectif', required=True)

    _count_positive = models.Constraint('CHECK(student_count > 0)', "L'effectif doit être positif.")


class ExamSubject(models.Model):
    _name = 'exam.subject'
    _description = 'Matière'

    name = fields.Char(string='Matière', required=True)
    code = fields.Char(string='Code', required=True)
    program_id = fields.Many2one('exam.program', string='Filière', required=True, ondelete='restrict')
    level = fields.Selection(LEVELS, string='Niveau', required=True)
    semester = fields.Selection(SEMESTERS, string='Semestre', required=True)

    _code_unique = models.Constraint('unique(code)', 'Ce code de matière existe déjà.')