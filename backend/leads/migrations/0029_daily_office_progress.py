from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [('leads', '0028_lead_return_date'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [migrations.CreateModel(
        name='DailyOfficeProgress',
        fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('date', models.DateField(db_index=True)),
            ('code', models.CharField(max_length=32)),
            ('progress', models.PositiveSmallIntegerField(default=0)),
            ('updated_at', models.DateTimeField(auto_now=True)),
            ('updated_by', models.ForeignKey(null=True, on_delete=django.db.models.deletion.SET_NULL, related_name='+', to=settings.AUTH_USER_MODEL)),
        ],
        options={'ordering': ['date', 'code'], 'constraints': [models.UniqueConstraint(fields=('date', 'code'), name='unique_daily_office_progress')]},
    )]
