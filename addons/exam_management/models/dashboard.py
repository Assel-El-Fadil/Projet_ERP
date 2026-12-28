from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

from odoo import api, fields, models

from .assignment import overlapping


def to_utc(date, hour):
    h, m = divmod(round(hour * 60), 60)
    local = datetime.combine(date, time(h, m), ZoneInfo('Africa/Casablanca'))
    return local.astimezone(timezone.utc).replace(tzinfo=None)


class ExamRoom(models.Model):
    _inherit = 'exam.room'

    line_ids = fields.One2many('exam.room.line', 'room_id')
    exam_count = fields.Integer(compute='_compute_exam_count')

    @api.depends('line_ids')
    def _compute_exam_count(self):
        for room in self:
            room.exam_count = len(room.line_ids)

    def action_view_exams(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': f"Examens : {self.name}",
            'res_model': 'exam.exam',
            'view_mode': 'list,calendar,form',
            'domain': [('line_ids.room_id', '=', self.id)],
        }


class ExamProctor(models.Model):
    _inherit = 'exam.proctor'

    assignment_ids = fields.One2many('exam.assignment', 'proctor_id')
    assignment_count = fields.Integer(compute='_compute_assignment_count')

    @api.depends('assignment_ids')
    def _compute_assignment_count(self):
        for proctor in self:
            proctor.assignment_count = len(proctor.assignment_ids)

    def action_view_assignments(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': f"Surveillances : {self.name}",
            'res_model': 'exam.assignment',
            'view_mode': 'list,calendar',
            'domain': [('proctor_id', '=', self.id)],
        }


class ExamExam(models.Model):
    _inherit = 'exam.exam'

    room_names = fields.Char(string='Salles', compute='_compute_names')
    proctor_names = fields.Char(string='Surveillants', compute='_compute_names')

    @api.depends('line_ids.room_id.name', 'line_ids.assignment_ids.proctor_id.name')
    def _compute_names(self):
        for exam in self:
            exam.room_names = ', '.join(exam.line_ids.room_id.mapped('name'))
            exam.proctor_names = ', '.join(
                exam.line_ids.assignment_ids.proctor_id.mapped('name'))


class ExamAssignment(models.Model):
    _inherit = 'exam.assignment'

    room_id = fields.Many2one(related='line_id.room_id', string='Salle')

    @api.depends('exam_id.name', 'line_id.room_id.name')
    def _compute_display_name(self):
        for a in self:
            a.display_name = f"{a.exam_id.name} - {a.line_id.room_id.name}"


class ExamAvailabilityWizard(models.TransientModel):
    _name = 'exam.availability.wizard'
    _description = 'Disponibilité des salles'

    slot_id = fields.Many2one('exam.slot', string='Date et créneau')
    room_ids = fields.Many2many('exam.room', string='Salles libres', compute='_compute_rooms')

    @api.depends('slot_id')
    def _compute_rooms(self):
        for wizard in self:
            slot = wizard.slot_id
            if not slot:
                wizard.room_ids = False
                continue
            period = overlapping(to_utc(slot.date, slot.hour_start),
                                 to_utc(slot.date, slot.hour_end))
            busy = self.env['exam.room.line'].search(period).room_id
            busy |= self.env['exam.unavailability'].search(
                [('room_id', '!=', False)] + period).room_id
            wizard.room_ids = self.env['exam.room'].search([]) - busy