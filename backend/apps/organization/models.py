from django.core.exceptions import ValidationError
from django.db import models


class Department(models.Model):
    name = models.CharField(max_length=200)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="children")

    class Meta:
        db_table = "departments"

    def clean(self):
        super().clean()
        current, seen = self.parent, {self.pk}
        while current is not None:
            if current.pk in seen:
                raise ValidationError({"parent": "Цикл в структуре подразделений"})
            seen.add(current.pk)
            current = current.parent

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class Position(models.Model):
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True, null=True)

    class Meta:
        db_table = "positions"

    def __str__(self):
        return self.name
