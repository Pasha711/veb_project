from django.db import models


class Tea(models.Model):
    name = models.CharField(max_length=120)
    tea_type = models.CharField(max_length=50)
    country = models.CharField(max_length=80)
    price = models.DecimalField(max_digits=8, decimal_places=2)

    def __str__(self):
        return self.name