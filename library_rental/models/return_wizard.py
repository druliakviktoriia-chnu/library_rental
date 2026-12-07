from odoo import api, fields, models
from odoo.exceptions import UserError

from .copy import CONDITIONS
from .loan import FINE_PER_DAY


class LibraryReturnWizard(models.TransientModel):
    _name = 'library.return.wizard'
    _description = 'Return Book Wizard'

    mode = fields.Selection(
        [('selected', 'Вибрані видачі'),
         ('all_member', 'Усі активні видачі читача')],
        default='selected', required=True, string='Режим')
    member_id = fields.Many2one('library.member', string='Читач')
    return_date = fields.Date(
        string='Дата повернення', required=True,
        default=fields.Date.context_today)
    notes = fields.Text(string='Примітки')
    line_ids = fields.One2many(
        'library.return.wizard.line', 'wizard_id', string='Видачі')
    total_fine = fields.Float(
        compute='_compute_total_fine', string='Штраф разом (UAH)')

    @api.model
    def _line_vals(self, loan):
        return {
            'loan_id': loan.id,
            'condition_on_return': loan.copy_id.condition,
        }

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        ctx = self.env.context
        if ctx.get('default_loan_id'):
            loan_ids = [ctx['default_loan_id']]
        elif ctx.get('active_model') == 'library.loan':
            loan_ids = ctx.get('active_ids', [])
        else:
            loan_ids = []
        loans = self.env['library.loan'].browse(loan_ids).filtered(
            lambda l: l.state == 'active')
        if loans and 'line_ids' in fields_list:
            res['line_ids'] = [(0, 0, self._line_vals(l)) for l in loans]
        return res

    @api.depends('line_ids.fine_preview')
    def _compute_total_fine(self):
        for wiz in self:
            wiz.total_fine = sum(wiz.line_ids.mapped('fine_preview'))

    @api.onchange('mode', 'member_id')
    def _onchange_mode_member(self):
        if self.mode == 'all_member':
            loans = self.env['library.loan']
            if self.member_id:
                loans = loans.search([
                    ('member_id', '=', self.member_id.id),
                    ('state', '=', 'active')])
            self.line_ids = [(5, 0, 0)] + [
                (0, 0, self._line_vals(l)) for l in loans]

    def action_confirm(self):
        self.ensure_one()
        if not self.line_ids:
            raise UserError('Немає жодної видачі для повернення.')
        if self.return_date > fields.Date.context_today(self):
            raise UserError('Дата повернення не може бути в майбутньому.')
        loans = self.line_ids.mapped('loan_id')
        if len(loans) != len(self.line_ids):
            raise UserError('Одна й та сама видача вказана двічі.')
        for line in self.line_ids:
            if line.loan_id.state != 'active':
                raise UserError(
                    'Видача примірника %s уже закрита.'
                    % line.loan_id.copy_id.inventory_number)
        for line in self.line_ids:
            line.loan_id.write({
                'state': 'returned',
                'return_date': self.return_date,
            })
            line.loan_id.copy_id.condition = line.condition_on_return
        return {'type': 'ir.actions.act_window_close'}


class LibraryReturnWizardLine(models.TransientModel):
    _name = 'library.return.wizard.line'
    _description = 'Return Wizard Line'

    wizard_id = fields.Many2one(
        'library.return.wizard', required=True, ondelete='cascade')
    loan_id = fields.Many2one(
        'library.loan', string='Видача', required=True,
        domain=[('state', '=', 'active')])
    copy_id = fields.Many2one(related='loan_id.copy_id', string='Примірник')
    member_id = fields.Many2one(related='loan_id.member_id', string='Читач')
    due_date = fields.Date(related='loan_id.due_date', string='Повернути до')
    condition_on_return = fields.Selection(
        CONDITIONS, required=True, default='good', string='Стан при поверненні')
    fine_preview = fields.Float(
        compute='_compute_fine_preview', string='Штраф (UAH)')

    @api.depends('loan_id.due_date', 'wizard_id.return_date')
    def _compute_fine_preview(self):
        for line in self:
            due = line.loan_id.due_date
            ret = line.wizard_id.return_date
            if due and ret and ret > due:
                line.fine_preview = (ret - due).days * FINE_PER_DAY
            else:
                line.fine_preview = 0.0

    @api.onchange('loan_id')
    def _onchange_loan_id(self):
        if self.loan_id:
            self.condition_on_return = self.loan_id.copy_id.condition