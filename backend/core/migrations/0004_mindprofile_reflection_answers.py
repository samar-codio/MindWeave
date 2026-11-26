from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("core", "0003_coachmessage"),
    ]

    operations = [
        migrations.AddField(
            model_name="mindprofile",
            name="reflection_answers",
            field=models.JSONField(blank=True, default=dict),
        ),
    ]
