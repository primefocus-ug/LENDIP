# Step 2: finalize — drop old varchar category column, sync ORM state.
# The DB already has: accounts_transactioncategory, accounts_expensetype,
# expense_type_id column, and category_id INTEGER column from partial runs.
# All we need to do is drop the stale varchar 'category' column.
import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    atomic = False

    dependencies = [
        ('accounts', '0006_expensetype_transactioncategory_and_more'),
    ]

    operations = [
        # Sync ORM state for tables that already exist in the DB.
        migrations.SeparateDatabaseAndState(
            database_operations=[],
            state_operations=[
                migrations.CreateModel(
                    name='TransactionCategory',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('name', models.CharField(max_length=100, unique=True)),
                        ('description', models.TextField(blank=True)),
                        ('color', models.CharField(default='amber', max_length=20,
                            help_text='Badge colour: teal, amber, red, green, blue, purple')),
                        ('is_active', models.BooleanField(default=True)),
                        ('created_at', models.DateTimeField(auto_now_add=True)),
                    ],
                    options={
                        'verbose_name': 'Transaction Category',
                        'verbose_name_plural': 'Transaction Categories',
                        'ordering': ['name'],
                    },
                ),
                migrations.CreateModel(
                    name='ExpenseType',
                    fields=[
                        ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                        ('name', models.CharField(max_length=100)),
                        ('description', models.TextField(blank=True)),
                        ('is_active', models.BooleanField(default=True)),
                        ('created_at', models.DateTimeField(auto_now_add=True)),
                        ('category', models.ForeignKey(
                            on_delete=django.db.models.deletion.PROTECT,
                            related_name='expense_types',
                            to='accounts.transactioncategory',
                        )),
                    ],
                    options={
                        'verbose_name': 'Expense Type',
                        'verbose_name_plural': 'Expense Types',
                        'ordering': ['category__name', 'name'],
                    },
                ),
                migrations.AlterUniqueTogether(
                    name='expensetype',
                    unique_together={('category', 'name')},
                ),
                migrations.AddField(
                    model_name='expense',
                    name='expense_type',
                    field=models.ForeignKey(
                        blank=True, null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name='expenses',
                        to='accounts.expensetype',
                    ),
                ),
                migrations.AlterField(
                    model_name='expense',
                    name='category',
                    field=models.ForeignKey(
                        blank=True, null=True,
                        on_delete=django.db.models.deletion.PROTECT,
                        related_name='expenses',
                        to='accounts.transactioncategory',
                    ),
                ),
            ],
        ),

        # Drop the stale old varchar column from the actual database.
        migrations.RunSQL(
            sql="ALTER TABLE accounts_expense DROP COLUMN category",
            reverse_sql=migrations.RunSQL.noop,
        ),
    ]
