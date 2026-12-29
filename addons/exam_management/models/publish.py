from markupsafe import Markup

from odoo import Command, api, fields, models
from odoo.exceptions import UserError


class ExamChangeTracker(models.AbstractModel):
    """Flags the session when its planning changes."""
    _name = 'exam.change.tracker'
    _description = 'Suivi des modifications'

    @api.model_create_multi
    def create(self, vals_list):
        records = super().create(vals_list)
        records._get_sessions()._flag_changed()
        return records

    def write(self, vals):
        sessions = self._get_sessions()
        result = super().write(vals)
        (sessions | self._get_sessions())._flag_changed()
        return result

    def unlink(self):
        sessions = self._get_sessions()
        result = super().unlink()
        sessions._flag_changed()
        return result


class ExamExam(models.Model):
    _name = 'exam.exam'
    _inherit = ['exam.exam', 'exam.change.tracker']

    def _get_sessions(self):
        return self.session_id


class ExamRoomLine(models.Model):
    _name = 'exam.room.line'
    _inherit = ['exam.room.line', 'exam.change.tracker']

    def _get_sessions(self):
        return self.exam_id.session_id


class ExamAssignment(models.Model):
    _name = 'exam.assignment'
    _inherit = ['exam.assignment', 'exam.change.tracker']

    def _get_sessions(self):
        return self.line_id.exam_id.session_id


class ExamSlot(models.Model):
    _name = 'exam.slot'
    _inherit = ['exam.slot', 'exam.change.tracker']

    def _get_sessions(self):
        return self.exam_ids.session_id


class ExamNotification(models.Model):
    _name = 'exam.notification'
    _description = 'Notification envoyée'
    _order = 'id desc'

    session_id = fields.Many2one('exam.session', string='Session', required=True, ondelete='cascade')
    proctor_id = fields.Many2one('exam.proctor', string='Surveillant', required=True, ondelete='cascade')
    kind = fields.Selection([('new', 'Initiale'), ('update', 'Mise à jour')], string='Type')
    content = fields.Text(string='Surveillances envoyées')
    mail_id = fields.Many2one('mail.mail', string='E-mail', ondelete='set null')
    mail_state = fields.Selection(related='mail_id.state', string='Statut')
    failure_reason = fields.Text(related='mail_id.failure_reason', string='Erreur')


class ExamSession(models.Model):
    _inherit = 'exam.session'

    published_once = fields.Boolean(readonly=True, copy=False)

    def _flag_changed(self):
        for session in self.filtered(lambda s: s.state in ('validated', 'published')):
            session.state = 'modified' if session.published_once else 'draft'

    def _duty_text(self, proctor):
        duties = self.env['exam.assignment'].search(
            [('proctor_id', '=', proctor.id), ('session_id', '=', self.id)],
            order='date_start, id')
        return '\n'.join(
            ' | '.join(filter(None, [
                a.exam_id._date_label(), a.exam_id._time_label(), a.exam_id.name,
                a.line_id.room_id.name, a.exam_id.instructions]))
            .replace('\n', ' ')
            for a in duties)

    def action_publish(self):
        self.ensure_one()
        self._check_validator()
        if self.state != 'validated':
            raise UserError("Validez la session avant de publier.")
        previous = self.env['exam.notification'].search([('session_id', '=', self.id)])
        proctors = self.exam_ids.line_ids.assignment_ids.proctor_id | previous.proctor_id
        self.write({'state': 'published', 'published_once': True})
        sent = 0
        for proctor in proctors:
            content = self._duty_text(proctor)
            delivered = previous.filtered(
                lambda n: n.proctor_id == proctor and n.mail_state != 'exception')
            last = delivered.sorted('id')[-1:]
            if (last.content or '') == content:
                continue  # nothing new for this person
            self._send_schedule(proctor, content, bool(last))
            sent += 1
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'type': 'success',
                'message': f"{sent} notification(s) traitée(s). Vérifiez le menu Envois.",
                'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'},
            },
        }

    def _send_schedule(self, proctor, content, is_update):
        schedule = self.env['exam.schedule'].search(
            [('session_id', '=', self.id), ('proctor_id', '=', proctor.id)])
        if not schedule:
            schedule = schedule.create({'session_id': self.id, 'proctor_id': proctor.id})

        subject = f"{'Mise à jour : ' if is_update else ''}Surveillances - {self.name}"
        body = Markup("<p>Bonjour {},</p>").format(proctor.name)
        attachments = []
        if content:
            body += Markup("<p>Voici vos surveillances :</p><ul>{}</ul>").format(
                Markup('').join(
                    Markup("<li>{}</li>").format(line) for line in content.split('\n')))
            pdf, _type = self.env['ir.actions.report']._render_qweb_pdf(
                'exam_management.report_schedule', res_ids=schedule.ids)
            attachments = [Command.create({
                'name': f"Planning - {proctor.name}.pdf",
                'raw': pdf,
                'mimetype': 'application/pdf',
            })]
        else:
            body += Markup("<p>Vous n'avez plus de surveillance dans cette session.</p>")
        body += Markup(
            '<p>Planning en ligne : <a href="{0}">{0}</a> '
            '(Examens &gt; Plannings individuels).</p>').format(self.get_base_url())

        mail = self.env['mail.mail'].sudo().create({
            'subject': subject,
            'email_from': self.env.company.email_formatted or self.env.user.email_formatted,
            'email_to': proctor.email,
            'body_html': body,
            'attachment_ids': attachments,
            'auto_delete': False,
        })
        mail.send()
        self.env['exam.notification'].sudo().create({
            'session_id': self.id,
            'proctor_id': proctor.id,
            'kind': 'update' if is_update else 'new',
            'content': content,
            'mail_id': mail.id,
        })
        if proctor.user_id:
            self.env['mail.thread'].message_notify(
                partner_ids=proctor.user_id.partner_id.ids, subject=subject, body=body)