from odoo import fields, models


class ExamUnavailability(models.Model):
    _name = 'exam.unavailability'
    _description = 'Indisponibilité'
    _order = 'date_start desc'

    room_id = fields.Many2one('exam.room', string='Salle', ondelete='cascade')
    proctor_id = fields.Many2one('exam.proctor', string='Surveillant', ondelete='cascade')
    date_start = fields.Datetime(string='Début', required=True)
    date_end = fields.Datetime(string='Fin', required=True)
    reason = fields.Char(string='Motif')

    _one_target = models.Constraint(
        'CHECK((room_id IS NULL) != (proctor_id IS NULL))',
        'Choisissez une salle ou un surveillant, pas les deux.')
    _dates_order = models.Constraint(
        'CHECK(date_end > date_start)',
        'La fin doit être après le début.')