from odoo import api, fields, models
from odoo.exceptions import ValidationError


def format_hour(value):
    hours, minutes = divmod(round(value * 60), 60)
    return f"{hours:02d}:{minutes:02d}"


class ExamSession(models.Model):
    _name = 'exam.session'
    _description = "Session d'examens"
    _order = 'date_start desc'

    name = fields.Char(string='Session', required=True)
    date_start = fields.Date(string='Du', required=True)
    date_end = fields.Date(string='Au', required=True)
    min_proctors = fields.Integer(string='Surveillants min. par salle', default=2)
    rest_minutes = fields.Integer(string='Repos entre surveillances (min)', default=0)
    state = fields.Selection([
        ('draft', 'Brouillon'),
        ('proposed', 'Proposé'),
        ('validated', 'Validé'),
        ('published', 'Publié'),
        ('modified', 'Modifié'),
    ], string='État', default='draft', required=True, readonly=True, copy=False)
    slot_ids = fields.One2many('exam.slot', 'session_id', string='Créneaux')
    exam_ids = fields.One2many('exam.exam', 'session_id', string='Épreuves')

    _dates_order = models.Constraint('CHECK(date_end >= date_start)', 'Dates de session invalides.')

    @api.constrains('date_start', 'date_end')
    def _check_slots_inside(self):
        self.slot_ids._check_inside_session()


class ExamSlot(models.Model):
    _name = 'exam.slot'
    _description = 'Créneau'
    _order = 'date, hour_start'

    session_id = fields.Many2one('exam.session', string='Session', required=True, ondelete='cascade')
    date = fields.Date(string='Date', required=True)
    hour_start = fields.Float(string='Début', required=True)
    hour_end = fields.Float(string='Fin', required=True)
    exam_ids = fields.One2many('exam.exam', 'slot_id', string='Épreuves')

    _hours_valid = models.Constraint(
        'CHECK(hour_start >= 0 AND hour_end < 24 AND hour_end > hour_start)',
        'Horaires invalides.')

    @api.depends('date', 'hour_start', 'hour_end')
    def _compute_display_name(self):
        for slot in self:
            if not slot.date:
                slot.display_name = 'Nouveau créneau'
                continue
            slot.display_name = (
                f"{slot.date:%d/%m/%Y} "
                f"{format_hour(slot.hour_start)}-{format_hour(slot.hour_end)}")

    @api.constrains('date', 'session_id')
    def _check_inside_session(self):
        for slot in self:
            session = slot.session_id
            if not session.date_start <= slot.date <= session.date_end:
                raise ValidationError("Le créneau est hors des dates de la session.")

    @api.constrains('hour_start', 'hour_end', 'session_id')
    def _check_exams_fit(self):
        self.exam_ids._check_slot()