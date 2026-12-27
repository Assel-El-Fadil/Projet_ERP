from datetime import timedelta

from odoo import api, fields, models
from odoo.exceptions import ValidationError


def overlapping(start, end):
    return [('date_start', '<', end), ('date_end', '>', start)]


class ExamRoomLine(models.Model):
    _name = 'exam.room.line'
    _description = "Salle d'une épreuve"

    exam_id = fields.Many2one('exam.exam', string='Épreuve', required=True, ondelete='cascade')
    room_id = fields.Many2one('exam.room', string='Salle', required=True, ondelete='restrict')
    student_count = fields.Integer(string='Étudiants', required=True)
    capacity = fields.Integer(related='room_id.capacity', string='Capacité')
    date_start = fields.Datetime(related='exam_id.date_start', store=True)
    date_end = fields.Datetime(related='exam_id.date_end', store=True)
    assignment_ids = fields.One2many('exam.assignment', 'line_id', string='Surveillants')
    proctor_names = fields.Char(string='Surveillants affectés', compute='_compute_proctor_names')

    _room_once = models.Constraint('unique(exam_id, room_id)', 'Salle déjà ajoutée à cette épreuve.')
    _count_positive = models.Constraint('CHECK(student_count > 0)', "Indiquez un nombre d'étudiants.")

    @api.depends('assignment_ids.proctor_id.name')
    def _compute_proctor_names(self):
        for line in self:
            line.proctor_names = ', '.join(line.assignment_ids.mapped('proctor_id.name'))

    @api.depends('room_id', 'exam_id.name')
    def _compute_display_name(self):
        for line in self:
            line.display_name = f"{line.exam_id.name} / {line.room_id.name}"

    @api.constrains('room_id', 'student_count', 'date_start', 'date_end')
    def _check_room(self):
        for line in self:
            room, exam = line.room_id, line.exam_id
            if not room.active:
                raise ValidationError(f"La salle {room.name} est archivée.")
            if line.student_count > room.capacity:
                raise ValidationError(f"{room.name} : capacité de {room.capacity} places dépassée.")
            if exam.room_type and room.room_type != exam.room_type:
                raise ValidationError(f"{room.name} n'est pas du type exigé par {exam.name}.")
            if not line.date_start:
                continue
            period = overlapping(line.date_start, line.date_end)
            if self.search_count([('id', '!=', line.id), ('room_id', '=', room.id)] + period):
                raise ValidationError(f"Conflit de salle : {room.name} est déjà occupée.")
            if self.env['exam.unavailability'].search_count([('room_id', '=', room.id)] + period):
                raise ValidationError(f"La salle {room.name} est indisponible.")


class ExamAssignment(models.Model):
    _name = 'exam.assignment'
    _description = 'Surveillance'
    _order = 'date_start'

    line_id = fields.Many2one('exam.room.line', string='Salle', required=True, ondelete='cascade')
    proctor_id = fields.Many2one('exam.proctor', string='Surveillant', required=True, ondelete='restrict')
    exam_id = fields.Many2one(related='line_id.exam_id', store=True)
    session_id = fields.Many2one(related='line_id.exam_id.session_id', store=True)
    day = fields.Date(related='line_id.exam_id.slot_id.date', store=True)
    date_start = fields.Datetime(related='line_id.date_start', store=True)
    date_end = fields.Datetime(related='line_id.date_end', store=True)

    _proctor_once = models.Constraint('unique(line_id, proctor_id)', 'Surveillant déjà affecté.')

    @api.constrains('proctor_id', 'line_id', 'date_start', 'date_end', 'day', 'session_id')
    def _check_proctor(self):
        for a in self:
            proctor, session = a.proctor_id, a.session_id
            if not proctor.active:
                raise ValidationError(f"{proctor.name} est inactif.")
            if len(a.line_id.assignment_ids) > session.max_proctors:
                raise ValidationError("Trop de surveillants dans cette salle.")
            if not a.date_start:
                continue
            others = [('id', '!=', a.id), ('proctor_id', '=', proctor.id)]
            period = overlapping(a.date_start, a.date_end)
            if self.search_count(others + period):
                raise ValidationError(f"{proctor.name} surveille déjà sur ce créneau.")
            rest = timedelta(minutes=session.rest_minutes)
            if rest and self.search_count(
                    others + overlapping(a.date_start - rest, a.date_end + rest)):
                raise ValidationError(f"{proctor.name} : temps de repos non respecté.")
            if self.env['exam.unavailability'].search_count(
                    [('proctor_id', '=', proctor.id)] + period):
                raise ValidationError(f"{proctor.name} est indisponible.")
            if self.search_count([('proctor_id', '=', proctor.id),
                                  ('day', '=', a.day)]) > proctor.max_per_day:
                raise ValidationError(f"{proctor.name} : limite journalière dépassée.")
            if self.search_count([('proctor_id', '=', proctor.id),
                                  ('session_id', '=', session.id)]) > proctor.max_per_session:
                raise ValidationError(f"{proctor.name} : limite de la session dépassée.")