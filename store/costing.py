"""Private indicative sheet-metal costing. Inputs are not stored."""
from decimal import Decimal, ROUND_HALF_UP, ROUND_CEILING
from django import forms


class CostForm(forms.Form):
    width = forms.DecimalField(label="გაშლილი სიგანე (მმ)", min_value=1, max_value=100000, max_digits=8, decimal_places=2)
    material = forms.DecimalField(label="მასალის ფასი (₾/მ²)", min_value=0, max_value=100000, max_digits=8, decimal_places=2)
    labor = forms.DecimalField(label="დამუშავების ხარჯი (₾/მ)", min_value=0, max_value=100000, max_digits=8, decimal_places=2)
    overhead = forms.DecimalField(label="სხვა ხარჯები (₾/მ)", min_value=0, max_value=100000, max_digits=8, decimal_places=2, initial=0)
    waste = forms.DecimalField(label="მასალის დამატებითი დანაკარგი (%)", min_value=0, max_value=100, max_digits=5, decimal_places=2, initial=0)
    margin = forms.DecimalField(label="სასურველი მარჟა გაყიდვის ფასიდან (%)", min_value=0, max_value=95, max_digits=4, decimal_places=2, initial=30)
    length = forms.DecimalField(label="ერთი დეტალის სიგრძე (მ)", min_value=Decimal("0.01"), max_value=1000, max_digits=7, decimal_places=2, initial=1)
    quantity = forms.IntegerField(label="დეტალების რაოდენობა", min_value=1, max_value=100000, initial=1)


def calculate_cost(data):
    cent = Decimal("0.01")
    material = data["width"] / 1000 * data["material"] * (1 + data["waste"] / 100)
    cost = material + data["labor"] + data["overhead"]
    price = (cost / (1 - data["margin"] / 100)).quantize(cent, rounding=ROUND_CEILING)
    meters = data["length"] * data["quantity"]
    rounded = lambda n: n.quantize(cent, rounding=ROUND_HALF_UP)
    return {"material": rounded(material), "cost": rounded(cost), "price": price,
            "meters": meters, "total_cost": rounded(cost * meters), "total_price": rounded(price * meters),
            "gross_profit": rounded((price - cost) * meters)}
