from odoo import api, fields, models
from odoo.exceptions import ValidationError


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

    @api.constrains('room_id', 'proctor_id', 'date_start', 'date_end')
    def _check_no_assignment(self):
        for u in self:
            period = [('date_start', '<', u.date_end), ('date_end', '>', u.date_start)]
            if u.room_id and self.env['exam.room.line'].search_count(
                    [('room_id', '=', u.room_id.id)] + period):
                raise ValidationError("La salle a déjà un examen sur cette période.")
            if u.proctor_id and self.env['exam.assignment'].search_count(
                    [('proctor_id', '=', u.proctor_id.id)] + period):
                raise ValidationError("Retirez d'abord les surveillances sur cette période.")