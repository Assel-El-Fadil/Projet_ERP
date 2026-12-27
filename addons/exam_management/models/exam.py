from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from odoo import api, fields, models
from odoo.exceptions import ValidationError

from .academic import LEVELS, SEMESTERS


class ExamExam(models.Model):
    _name = 'exam.exam'
    _description = 'Épreuve'
    _order = 'date_start, name'

    name = fields.Char(string='Intitulé', required=True, compute='_compute_name',
                       store=True, readonly=False)
    session_id = fields.Many2one('exam.session', string='Session', required=True, ondelete='restrict')
    subject_id = fields.Many2one('exam.subject', string='Matière', required=True, ondelete='restrict')
    code = fields.Char(related='subject_id.code', store=True)
    program_id = fields.Many2one(related='subject_id.program_id', store=True)
    level = fields.Selection(LEVELS, string='Niveau', related='subject_id.level', store=True)
    semester = fields.Selection(SEMESTERS, string='Semestre', related='subject_id.semester', store=True)
    exam_type = fields.Selection([
        ('normal', 'Examen normal'),
        ('retake', 'Rattrapage'),
        ('test', 'Contrôle'),
    ], string='Type', required=True, default='normal')
    group_ids = fields.Many2many('exam.group', string='Groupes')
    student_count = fields.Integer(string='Effectif', compute='_compute_student_count', store=True)
    responsible_id = fields.Many2one('exam.proctor', string='Responsable')
    room_type = fields.Selection([
        ('class', 'Salle classique'),
        ('amphi', 'Amphithéâtre'),
        ('lab', 'Laboratoire informatique'),
    ], string='Type de salle exigé')
    instructions = fields.Text(string='Consignes')
    slot_id = fields.Many2one('exam.slot', string='Créneau', ondelete='restrict')
    duration = fields.Float(string='Durée', required=True, default=2.0)
    date_start = fields.Datetime(string='Début', compute='_compute_dates', store=True)
    date_end = fields.Datetime(string='Fin', compute='_compute_dates', store=True)
    line_ids = fields.One2many('exam.room.line', 'exam_id', string='Salles')

    _duration_positive = models.Constraint('CHECK(duration > 0)', 'La durée doit être positive.')

    @api.depends('subject_id')
    def _compute_name(self):
        for exam in self:
            exam.name = exam.subject_id.name

    @api.depends('group_ids.student_count')
    def _compute_student_count(self):
        for exam in self:
            exam.student_count = sum(exam.group_ids.mapped('student_count'))

    @api.depends('slot_id.date', 'slot_id.hour_start', 'duration')
    def _compute_dates(self):
        for exam in self:
            if not exam.slot_id:
                exam.date_start = exam.date_end = False
                continue
            h, m = divmod(round(exam.slot_id.hour_start * 60), 60)
            local = datetime.combine(exam.slot_id.date, time(h, m),
                                     ZoneInfo('Africa/Casablanca'))
            start = local.astimezone(timezone.utc).replace(tzinfo=None)
            exam.date_start = start
            exam.date_end = start + timedelta(hours=exam.duration)

    @api.constrains('slot_id', 'duration', 'session_id')
    def _check_slot(self):
        for exam in self.filtered('slot_id'):
            slot = exam.slot_id
            if slot.session_id != exam.session_id:
                raise ValidationError("Le créneau appartient à une autre session.")
            if exam.duration > slot.hour_end - slot.hour_start + 0.001:
                raise ValidationError(f"{exam.name} : la durée dépasse le créneau.")

    @api.constrains('group_ids', 'date_start', 'date_end')
    def _check_groups(self):
        for exam in self.filtered(lambda e: e.date_start and e.group_ids):
            clash = self.search([
                ('id', '!=', exam.id),
                ('group_ids', 'in', exam.group_ids.ids),
                ('date_start', '<', exam.date_end),
                ('date_end', '>', exam.date_start),
            ], limit=1)
            if clash:
                raise ValidationError(f"Conflit de groupe entre {exam.name} et {clash.name}.")