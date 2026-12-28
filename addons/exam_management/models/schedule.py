from odoo import api, fields, models
from odoo.exceptions import UserError

from .session import format_hour


class ExamSchedule(models.Model):
    _name = 'exam.schedule'
    _description = 'Planning individuel'

    proctor_id = fields.Many2one('exam.proctor', string='Surveillant', required=True, ondelete='cascade')
    session_id = fields.Many2one('exam.session', string='Session', required=True, ondelete='cascade')

    _once = models.Constraint('unique(proctor_id, session_id)', 'Ce planning existe déjà.')

    @api.depends('proctor_id.name', 'session_id.name')
    def _compute_display_name(self):
        for s in self:
            s.display_name = f"{s.proctor_id.name} - {s.session_id.name}"

    def _get_duties(self):
        self.ensure_one()
        return self.env['exam.assignment'].search([
            ('proctor_id', '=', self.proctor_id.id),
            ('session_id', '=', self.session_id.id),
        ], order='date_start')


class ExamExam(models.Model):
    _inherit = 'exam.exam'

    def _date_label(self):
        return self.slot_id.date.strftime('%d/%m/%Y') if self.slot_id else ''

    def _time_label(self):
        if not self.slot_id:
            return ''
        start = self.slot_id.hour_start
        return f"{format_hour(start)} - {format_hour(start + self.duration)}"


class ExamSession(models.Model):
    _inherit = 'exam.session'

    def _get_planning(self):
        self.ensure_one()
        return self.exam_ids.filtered('slot_id').sorted(lambda e: (e.date_start, e.name))

    def action_print_planning(self):
        self.ensure_one()
        return self.env.ref('exam_management.action_report_planning').report_action(self)

    def action_print_schedules(self):
        self.ensure_one()
        Schedule = self.env['exam.schedule']
        proctors = self.exam_ids.line_ids.assignment_ids.proctor_id
        if not proctors:
            raise UserError("Aucune surveillance affectée dans cette session.")
        schedules = Schedule.search([('session_id', '=', self.id),
                                     ('proctor_id', 'in', proctors.ids)])
        schedules |= Schedule.create([
            {'session_id': self.id, 'proctor_id': p.id}
            for p in proctors - schedules.proctor_id])
        return self.env.ref('exam_management.action_report_schedule').report_action(schedules)