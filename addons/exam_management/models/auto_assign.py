from odoo import fields, models
from odoo.exceptions import UserError, ValidationError

from .assignment import overlapping


class ExamSession(models.Model):
    _inherit = 'exam.session'

    issues = fields.Text(string='Contraintes non satisfaites', readonly=True, copy=False)

    def action_auto_assign(self):
        self.ensure_one()
        if self.state not in ('draft', 'proposed'):
            raise UserError("Remettez la session en brouillon avant de générer.")
        issues = []
        for exam in self.exam_ids.sorted('student_count', reverse=True):
            if not exam.student_count:
                issues.append(f"{exam.name} : aucun groupe.")
            elif exam.line_ids:
                issues += self._complete_exam(exam)  # keep manual choices
            else:
                issues += self._place_exam(exam)
        self.write({'state': 'proposed', 'issues': '\n'.join(issues)})

    def _complete_exam(self, exam):
        """Add missing surveillants to rooms chosen by hand."""
        issues = []
        if not exam.slot_id:
            issues.append(f"{exam.name} : salles choisies mais aucun créneau.")
        if sum(exam.line_ids.mapped('student_count')) != exam.student_count:
            issues.append(f"{exam.name} : places affectées différentes de l'effectif.")
        if exam.slot_id:
            for line in exam.line_ids:
                if self._fill_proctors(line):
                    issues.append(f"{exam.name} / {line.room_id.name} : surveillants insuffisants.")
        return issues

    def _place_exam(self, exam):
        slots = exam.slot_id or self.slot_ids
        reason = "aucun créneau défini"
        # first look for a fully staffed slot, then accept a partial one
        for require_full in (True, False):
            for slot in slots:
                try:
                    with self.env.cr.savepoint():
                        issues = self._try_slot(exam, slot, require_full)
                    return issues
                except ValidationError as error:
                    reason = str(error)
        return [f"{exam.name} : non planifié ({reason})"]

    def _try_slot(self, exam, slot, require_full):
        exam.slot_id = slot
        self.env.flush_all()  # computes the dates and checks slot and groups
        rooms = self._pick_rooms(exam)
        if not rooms:
            raise ValidationError("pas assez de places libres")
        issues = []
        for room, seats in rooms:
            line = self.env['exam.room.line'].create({
                'exam_id': exam.id, 'room_id': room.id, 'student_count': seats})
            if self._fill_proctors(line):
                if require_full:
                    raise ValidationError("surveillants insuffisants")
                issues.append(f"{exam.name} / {room.name} : surveillants insuffisants.")
        return issues

    def _pick_rooms(self, exam):
        period = overlapping(exam.date_start, exam.date_end)
        busy = self.env['exam.room.line'].search(
            [('exam_id', '!=', exam.id)] + period).room_id
        busy |= self.env['exam.unavailability'].search(
            [('room_id', '!=', False)] + period).room_id
        domain = [('room_type', '=', exam.room_type)] if exam.room_type else []
        rooms = self.env['exam.room'].search(domain) - busy

        remaining = exam.student_count
        fitting = rooms.filtered(lambda r: r.capacity >= remaining).sorted('capacity')
        if fitting:
            return [(fitting[0], remaining)]
        chosen = []
        for room in rooms.sorted('capacity', reverse=True):
            seats = min(room.capacity, remaining)
            chosen.append((room, seats))
            remaining -= seats
            if not remaining:
                return chosen
        return []

    def _fill_proctors(self, line):
        """Return the number of surveillants still missing."""
        Assignment = self.env['exam.assignment']
        missing = self.min_proctors - len(line.assignment_ids)
        candidates = self.env['exam.proctor'].search([]).sorted(
            key=lambda p: (Assignment.search_count(
                [('proctor_id', '=', p.id), ('session_id', '=', self.id)]), p.name))
        for proctor in candidates:
            if missing <= 0:
                break
            if proctor in line.assignment_ids.proctor_id:
                continue
            try:
                with self.env.cr.savepoint():
                    Assignment.create({'line_id': line.id, 'proctor_id': proctor.id})
                    self.env.flush_all()
                missing -= 1
            except ValidationError:
                continue
        return max(missing, 0)