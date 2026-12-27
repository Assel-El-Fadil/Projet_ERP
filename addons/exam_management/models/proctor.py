from odoo import fields, models


class ExamProctor(models.Model):
    _name = 'exam.proctor'
    _description = 'Surveillant'
    _order = 'name'

    name = fields.Char(string='Nom et prénom', required=True)
    matricule = fields.Char(string='Matricule', required=True)
    email = fields.Char(string='E-mail professionnel', required=True)
    department = fields.Char(string='Département / Service')
    proctor_type = fields.Selection([
        ('permanent', 'Enseignant permanent'),
        ('vacataire', 'Vacataire'),
        ('admin', 'Personnel administratif'),
    ], string='Type', required=True, default='permanent')
    max_per_day = fields.Integer(string='Max par jour', default=2)
    max_per_session = fields.Integer(string='Max par session', default=10)
    active = fields.Boolean(string='Actif', default=True)
    user_id = fields.Many2one('res.users', string='Utilisateur Odoo')
    unavailability_ids = fields.One2many(
        'exam.unavailability', 'proctor_id', string='Indisponibilités')

    _matricule_unique = models.Constraint('unique(matricule)', 'Le matricule doit être unique.')
    _limits_positive = models.Constraint(
        'CHECK(max_per_day > 0 AND max_per_session > 0)',
        'Les limites doivent être positives.')