from tortoise import fields
from tortoise.models import Model


class TagModel(Model):
    id = fields.IntField(primary_key=True)
    label = fields.CharField(max_length=40)

    class Meta(Model.Meta):
        table = "tags"
