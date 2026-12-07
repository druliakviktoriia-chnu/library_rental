from odoo import api, fields, models
from odoo.exceptions import ValidationError

from .book import check_year_value

CONDITIONS = [('new', 'New'), ('good', 'Good'), ('damaged', 'Damaged')]


class LibraryCopy(models.Model):
    _name = 'library.copy'
    _description = 'Library Book Copy'
    _rec_name = 'inventory_number'

    book_id = fields.Many2one(
        'library.book', string='Book', required=True, ondelete='restrict')
    inventory_number = fields.Char(required=True)
    condition = fields.Selection(CONDITIONS, default='good', required=True)
    publication_year = fields.Char(string='Рік публікації', size=4)

    @api.constrains('publication_year', 'book_id')
    def _check_publication_year(self):
        for copy in self:
            check_year_value(copy.publication_year, 'Рік публікації')
            book_year = copy.book_id.publish_year
            if (copy.publication_year and book_year
                    and copy.publication_year < book_year):
                raise ValidationError(
                    'Рік публікації примірника (%s) не може бути раніше за '
                    'рік видання книги (%s).' % (
                        copy.publication_year, book_year))