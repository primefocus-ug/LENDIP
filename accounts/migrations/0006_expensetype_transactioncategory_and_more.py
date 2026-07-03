# Generated — step 1: clear stale text category values before FK conversion
from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0005_capitalinjection_expense'),
    ]

    operations = [
        # Wipe the old TextChoices string (e.g. 'PAYROLL') so the next
        # migration can safely convert the column to a nullable FK integer.
        migrations.RunSQL(
            sql="UPDATE accounts_expense SET category = ''",
            reverse_sql=migrations.RunSQL.noop,
        ),
    ]
