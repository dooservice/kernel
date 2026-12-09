from tortoise import fields, migrations
from tortoise.migrations import operations as ops


class Migration(migrations.Migration):
    initial = True

    operations = [
        ops.CreateModel(
            name="TagModel",
            fields=[
                ("id", fields.IntField(primary_key=True)),
                ("label", fields.CharField(max_length=40)),
            ],
            options={"table": "tags", "app": "tags", "pk_attr": "id"},
        ),
    ]
