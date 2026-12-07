import re
from datetime import date

from odoo import api, fields, models
from odoo.exceptions import ValidationError

YEAR_PATTERN = re.compile(r'^\d{4}$')


def check_year_value(year, label):
    """Рік має складатися рівно з 4 цифр і не бути з майбутнього."""
    if not year:
        return
    if not YEAR_PATTERN.match(year) or int(year) < 1000:
        raise ValidationError(
            '%s: рік має містити рівно 4 цифри (наприклад, 1955).' % label)
    if int(year) > date.today().year:
        raise ValidationError('%s: рік не може бути в майбутньому.' % label)


class LibraryBook(models.Model):
    _name = 'library.book'
    _description = 'Library Book'

    name = fields.Char(string='Title', required=True)
    author = fields.Char(required=True)
    isbn = fields.Char(string='ISBN')
    publish_year = fields.Char(string='Рік видання', size=4)
    cover_image = fields.Image(string='Обкладинка', max_width=1024, max_height=1024)
    copy_ids = fields.One2many('library.copy', 'book_id', string='Copies')

    @api.constrains('publish_year')
    def _check_publish_year(self):
        for book in self:
            check_year_value(book.publish_year, 'Рік видання')
            for copy in book.copy_ids:
                if (book.publish_year and copy.publication_year
                        and copy.publication_year < book.publish_year):
                    raise ValidationError(
                        'Рік видання книги (%s) не може бути пізнішим за рік '
                        'публікації примірника %s (%s).' % (
                            book.publish_year, copy.inventory_number,
                            copy.publication_year))