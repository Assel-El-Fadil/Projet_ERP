from odoo import api, fields, models


class ExamRoom(models.Model):
    _name = 'exam.room'
    _description = 'Salle'
    _order = 'code'

    name = fields.Char(string='Nom', required=True)
    code = fields.Char(string='Code', required=True)
    capacity = fields.Integer(string='Capacité', required=True)
    room_type = fields.Selection([
        ('class', 'Salle classique'),
        ('amphi', 'Amphithéâtre'),
        ('lab', 'Laboratoire informatique'),
    ], string='Type', required=True, default='class')
    active = fields.Boolean(default=True)
    state = fields.Selection([
        ('available', 'Disponible'),
        ('unavailable', 'Indisponible'),
    ], string='État', compute='_compute_state')
    unavailability_ids = fields.One2many(
        'exam.unavailability', 'room_id', string='Indisponibilités')

    _code_unique = models.Constraint('unique(code)', 'Le code de la salle doit être unique.')
    _capacity_positive = models.Constraint('CHECK(capacity > 0)', 'La capacité doit être positive.')

    @api.depends('unavailability_ids.date_start', 'unavailability_ids.date_end')
    def _compute_state(self):
        now = fields.Datetime.now()
        for room in self:
            busy = room.unavailability_ids.filtered(
                lambda u: u.date_start and u.date_end
                and u.date_start <= now < u.date_end)
            room.state = 'unavailable' if busy else 'available'