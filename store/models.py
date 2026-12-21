from django.db import models
from blog.utils import validate_image_size, compress_and_optimize_image
from django.utils.text import slugify
import hashlib
from django.core.validators import MinValueValidator
from django.core.exceptions import ValidationError


class Category(models.Model):
    name = models.CharField(max_length=255, unique=True)

    def __str__(self):
        return self.name


class Product(models.Model):
    name = models.CharField(max_length=255)
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="products",
    )
    color = models.CharField(max_length=255, blank=True, null=True)
    description = models.TextField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    discount_percentage = models.DecimalField(
        max_digits=5, decimal_places=2, default=0.00
    )  # Discount (0 - 100%)
    image = models.ImageField(
        upload_to="store/product_images/",
        blank=True,
        null=True,
        validators=[validate_image_size],
    )
    stock = models.PositiveIntegerField(default=0)
    slug = models.SlugField(unique=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        if self.discount_percentage < 0 or self.discount_percentage > 100:
            raise ValueError("Discount percentage must be between 0 and 100.")
        super().save(*args, **kwargs)

    def final_price(self):
        """Calculate price after discount"""
        return self.price * (1 - self.discount_percentage / 100)


class Variation(models.Model):
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name="variations"
    )
    name = models.CharField(
        max_length=255
    )  # Example: "1.5mm Thickness", "Aluminum", etc.
    price_adjustment = models.DecimalField(
        max_digits=10, decimal_places=2, default=0.00
    )
    stock = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"{self.product.name} - {self.name}"

    def final_price(self):
        """Calculate variation price after discount"""
        return (self.product.price + self.price_adjustment) * (
            1 - self.product.discount_percentage / 100
        )


class Order(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    total_price = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, default="Pending")
    access_key = models.CharField(max_length=255, unique=True, blank=True)

    # Customer Details
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    email = models.EmailField()
    phone_number = models.CharField(max_length=15, blank=True, null=True)
    shipping_address = models.TextField()
    access_key = models.CharField(max_length=255, blank=True)

    def generate_access_key(self):
        """Generate a consistent access key based on the user's email."""
        # Create a hash of the user's email (or user ID) for the access key
        return hashlib.sha256(self.email.encode("utf-8")).hexdigest()

    def save(self, *args, **kwargs):
        """Override save to set access key."""
        if not self.access_key:
            self.access_key = self.generate_access_key()
        print(f"Saving order with access_key: {self.access_key}")  # Debugging line

        super().save(*args, **kwargs)

    def __str__(self):
        return f"Order #{self.id} - {self.status}"


class OrderItem(models.Model):
    order = models.ForeignKey(Order, related_name="items", on_delete=models.CASCADE)
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    quantity = models.PositiveIntegerField()
    price = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return f"{self.product.name} x {self.quantity}"

# New manufacturing catalogue; old checkout models are not exposed.
class CatalogueCategory(models.Model):
    slug = models.SlugField("მისამართი", unique=True)
    name_ka = models.CharField("სახელი (KA)", max_length=160)
    name_ru = models.CharField("სახელი (RU)", max_length=160)
    name_en = models.CharField("სახელი (EN)", max_length=160)
    description_ka = models.TextField("აღწერა (KA)", blank=True)
    description_ru = models.TextField("აღწერა (RU)", blank=True)
    description_en = models.TextField("აღწერა (EN)", blank=True)
    position = models.PositiveIntegerField("რიგი", default=0)
    active = models.BooleanField("აქტიური", default=True)

    class Meta:
        ordering = ["position", "id"]
        verbose_name = "კატეგორია"
        verbose_name_plural = "კატეგორიები"

    def __str__(self):
        return self.name_ka


from .configurator import SHAPES, validate_limits
from django.conf import settings

class CatalogueProduct(models.Model):
    price_per_meter = models.DecimalField("ფასი მეტრზე (₾)", max_digits=10, decimal_places=2, blank=True, null=True, validators=[MinValueValidator(0)])
    price_per_piece = models.DecimalField("ფასი ცალზე (₾)", max_digits=10, decimal_places=2, blank=True, null=True, validators=[MinValueValidator(0)])
    photo_data = models.BinaryField(blank=True, default=bytes, editable=False)
    profile = models.CharField("დეტალის ფორმა", max_length=12, blank=True, choices=SHAPES, default="")
    dimension_limits = models.JSONField("ზომების დიაპაზონი (მმ)", default=dict, blank=True)
    category = models.ForeignKey(CatalogueCategory, on_delete=models.PROTECT, verbose_name="კატეგორია")
    slug = models.SlugField("მისამართი (ლათინურად)", unique=True)
    name_ka = models.CharField("სახელი (KA)", max_length=160)
    name_ru = models.CharField("სახელი (RU)", max_length=160)
    name_en = models.CharField("სახელი (EN)", max_length=160)
    description_ka = models.TextField("აღწერა (KA)")
    description_ru = models.TextField("აღწერა (RU)")
    description_en = models.TextField("აღწერა (EN)")
    material = models.CharField("მასალა / Material", max_length=160, blank=True)
    dimensions = models.CharField("ზომები / Dimensions", max_length=160, blank=True)
    thickness = models.CharField("სისქე / Thickness", max_length=100, blank=True)
    colors = models.CharField("ფერები / Colors", max_length=160, blank=True)
    image_url = models.URLField("ფოტოს HTTPS ბმული", max_length=500, blank=True)
    price = models.DecimalField("ფასი GEL", max_digits=10, decimal_places=2, blank=True, null=True,
                                validators=[MinValueValidator(0)])
    featured = models.BooleanField("მთავარ გვერდზე", default=False)
    published = models.BooleanField("გამოქვეყნებული", default=False)
    position = models.PositiveIntegerField("რიგი", default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["position", "id"]
        verbose_name = "პროდუქტი"
        verbose_name_plural = "პროდუქტები"

    def __str__(self):
        return self.name_ka

    def clean(self):
        super().clean()
        validate_limits(self.profile, self.dimension_limits)
        if self.image_url and not self.image_url.startswith("https://"):
            raise ValidationError({"image_url": "გამოიყენეთ HTTPS ბმული."})
        if self.published and any(not getattr(self, field).strip() for field in
                                  ("name_ka", "name_ru", "name_en", "description_ka", "description_ru", "description_en")):
            raise ValidationError("გამოსაქვეყნებლად შეავსეთ სამივე ენა.")

class Customer(models.Model):
    phone_key = models.CharField("ტელეფონის იდენტიფიკატორი", max_length=16, unique=True)
    name = models.CharField("სახელი", max_length=100)
    phone = models.CharField("ტელეფონი", max_length=32)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name","id"]
        verbose_name = "კლიენტი"
        verbose_name_plural = "კლიენტები"

    def __str__(self):
        return self.name

class QuoteRequest(models.Model):
    telegram_sent_at = models.DateTimeField("Telegram გაგზავნილია", null=True, blank=True, editable=False)
    customer = models.ForeignKey(Customer, null=True, blank=True, on_delete=models.SET_NULL, related_name="requests", verbose_name="კლიენტი")
    configuration = models.JSONField("კონფიგურაცია", default=dict, blank=True)
    follow_up = models.DateField("შემდეგი დაკავშირება", null=True, blank=True)
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, limit_choices_to={"is_staff": True}, verbose_name="პასუხისმგებელი")

    class Status(models.TextChoices):
        NEW = "new", "ახალი"
        CONTACTED = "contacted", "დაკავშირებული"
        QUOTED = "quoted", "ფასი შეთავაზებულია"
        ACCEPTED = "accepted", "მიღებული"
        CLOSED = "closed", "დახურული"

    product = models.ForeignKey(CatalogueProduct, null=True, blank=True, on_delete=models.SET_NULL, verbose_name="პროდუქტი")
    product_name = models.CharField("პროდუქტის დასახელება", max_length=160, blank=True)
    customer_name = models.CharField("სახელი", max_length=100)
    phone = models.CharField("ტელეფონი", max_length=32)
    dimensions = models.CharField("ზომები", max_length=200, blank=True)
    quantity = models.PositiveIntegerField("რაოდენობა", default=1)
    material = models.CharField("მასალა", max_length=160, blank=True)
    thickness = models.CharField("სისქე", max_length=100, blank=True)
    color = models.CharField("ფერი", max_length=100, blank=True)
    details = models.TextField("დამატებითი ინფორმაცია", max_length=2000, blank=True)
    locale = models.CharField("ენა", max_length=2)
    status = models.CharField("სტატუსი", max_length=12, choices=Status.choices, default=Status.NEW)
    quoted_price = models.DecimalField("შეთავაზებული ფასი GEL", max_digits=12, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)])
    staff_note = models.TextField("შიდა შენიშვნა", blank=True)
    created_at = models.DateTimeField("მიღებულია", auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = "ფასის მოთხოვნა"
        verbose_name_plural = "ფასის მოთხოვნები"

    def __str__(self):
        return f"#{self.pk} — {self.product_name or 'ინდივიდუალური დეტალი'}"


# Private questionnaire; never publishes unverified answers to the catalogue.
import uuid

class CraftsmanSurvey(models.Model):
    label = models.CharField("ვისთვისაა", max_length=120, default="ხელოსანი")
    token = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    active = models.BooleanField("ბმული აქტიურია", default=True)
    answers = models.JSONField(default=dict, blank=True, editable=False)
    draft = models.JSONField(default=dict, blank=True, editable=False)
    draft_revision = models.PositiveIntegerField(default=0, editable=False)
    draft_saved_at = models.DateTimeField(null=True, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    submitted_at = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        verbose_name = "ხელოსნის კითხვარი"
        verbose_name_plural = "ხელოსნის კითხვარები"
        ordering = ["-created_at"]

    def __str__(self):
        return self.label


class AdminSetupUse(models.Model):
    digest = models.CharField(max_length=64, unique=True)
    used_at = models.DateTimeField(auto_now_add=True)

PUBLIC_SOURCES = (("unknown","უცნობი / ძველი მონაცემები"),("direct","პირდაპირი"),("google","Google"),("google_ads","Google Ads"),("facebook","Facebook"),("meta_ads","Meta Ads"),("instagram","Instagram"),("bing","Bing"),("referral","სხვა საიტი"),("other","სხვა კამპანია"))


class DailyPublicEvent(models.Model):
    day = models.DateField("თარიღი")
    event = models.CharField("მოქმედება", max_length=20)
    page = models.CharField("გვერდი", max_length=12)
    language = models.CharField("ენა", max_length=2)
    source = models.CharField("წყარო", max_length=16, choices=PUBLIC_SOURCES, default="unknown")
    count = models.PositiveBigIntegerField("რაოდენობა", default=0)

    class Meta:
        ordering = ["-day", "event", "page", "language"]
        verbose_name = "ვიზიტის სტატისტიკა"
        verbose_name_plural = "ვიზიტების სტატისტიკა"
        constraints = [models.UniqueConstraint(fields=("day", "event", "page", "language", "source"), name="limona_daily_event_source_unique")]


class WorkshopVisit(models.Model):
    source = models.CharField("საიდან გაიგო ჩვენზე",max_length=16,choices=[("google","Google"),("facebook","Facebook"),("referral","რეკომენდაცია"),("passing","გზად გამოიარა"),("returning","განმეორებითი კლიენტი"),("other","სხვა"),("unknown","უცნობია")],default="unknown")
    ordered = models.BooleanField("შეუკვეთა",default=False)
    created_at = models.DateTimeField("ვიზიტის თარიღი",auto_now_add=True)

    class Meta:
        ordering = ["-created_at","-id"]
        verbose_name = "ადგილზე ვიზიტი"
        verbose_name_plural = "ადგილზე ვიზიტები"


class McpGrant(models.Model):
    scopes = models.CharField(max_length=64, default="mcp:read")
    client_digest = models.CharField(max_length=64)
    redirect_uri = models.CharField(max_length=500)
    challenge = models.CharField(max_length=43)
    code_digest = models.CharField(max_length=64,unique=True)
    code_expires = models.DateTimeField()
    code_used = models.BooleanField(default=False)
    access_digest = models.CharField(max_length=64,unique=True,null=True,blank=True)
    access_expires = models.DateTimeField(null=True,blank=True)
    refresh_digest = models.CharField(max_length=64,unique=True,null=True,blank=True)
    refresh_expires = models.DateTimeField(null=True,blank=True)
    revoked = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.CASCADE)

    class Meta:
        verbose_name = "MCP წვდომა"
        verbose_name_plural = "MCP წვდომები"
        ordering = ["-created_at"]


class McpWriteAudit(models.Model):
    grant = models.ForeignKey(McpGrant, on_delete=models.PROTECT)
    tool = models.CharField(max_length=64)
    target = models.CharField(max_length=128, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "MCP ცვლილება"
        verbose_name_plural = "MCP ცვლილებების ისტორია"


class WorkshopOrder(models.Model):
    class Status(models.TextChoices):
        NEW = "new", "მიღებულია"
        IN_PROGRESS = "in_progress", "მზადდება"
        READY = "ready", "მზადაა"
        DELIVERED = "delivered", "ჩაბარებულია"
        CANCELLED = "cancelled", "გაუქმებულია"

    quote = models.OneToOneField(QuoteRequest, null=True, blank=True, on_delete=models.SET_NULL, verbose_name="ფასის მოთხოვნა")
    customer_name = models.CharField("კლიენტი", max_length=100)
    phone = models.CharField("ტელეფონი", max_length=32, blank=True)
    specification = models.TextField("ნაწარმი, ზომები და რაოდენობა", max_length=4000)
    status = models.CharField("სტატუსი", max_length=16, choices=Status.choices, default=Status.NEW)
    due_date = models.DateField("შესრულების ვადა", null=True, blank=True)
    total = models.DecimalField("შეთანხმებული ფასი (₾)", max_digits=12, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)])
    paid = models.DecimalField("გადახდილია (₾)", max_digits=12, decimal_places=2, default=0, validators=[MinValueValidator(0)])
    cost = models.DecimalField("თვითღირებულება (₾)", max_digits=12, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0)])
    note = models.TextField("შიდა შენიშვნა", blank=True)
    created_at = models.DateTimeField("შექმნილია", auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        verbose_name = "საწარმოს შეკვეთა"
        verbose_name_plural = "საწარმოს შეკვეთები"

    def __str__(self):
        return f"#{self.pk} — {self.customer_name}"

    def clean(self):
        super().clean()
        if self.total is not None and self.paid is not None and self.paid > self.total:
            raise ValidationError({"paid": "გადახდილი თანხა შეთანხმებულ ფასს არ უნდა აღემატებოდეს."})

    @property
    def balance(self):
        return None if self.total is None else self.total - self.paid

    @property
    def gross_margin(self):
        return None if self.total is None or self.cost is None else self.total - self.cost


class CataloguePhoto(models.Model):
    product = models.ForeignKey(CatalogueProduct, on_delete=models.CASCADE, related_name="gallery", verbose_name="პროდუქტი")
    photo_data = models.BinaryField(editable=False, default=bytes)
    position = models.PositiveIntegerField("რიგი", default=0)
    alt_ka = models.CharField("აღწერა (KA)", max_length=160, blank=True)
    alt_ru = models.CharField("აღწერა (RU)", max_length=160, blank=True)
    alt_en = models.CharField("აღწერა (EN)", max_length=160, blank=True)

    class Meta:
        ordering = ["position", "id"]
        verbose_name = "პროდუქტის დამატებითი ფოტო"
        verbose_name_plural = "პროდუქტის დამატებითი ფოტოები"

    def __str__(self):
        return f"#{self.pk or 'new'}"


class Prospect(models.Model):
    company = models.CharField("კომპანია / დამკვეთი", max_length=200)
    project = models.CharField("პროექტი", max_length=250, blank=True)
    category = models.CharField("კლიენტის ტიპი", max_length=20, choices=[("contractor", "კონტრაქტორი"), ("roofer", "გადახურვის კომპანია / ხელოსანი"), ("developer", "დეველოპერი"), ("retailer", "მაღაზია / დისტრიბუტორი"), ("owner", "დამკვეთი"), ("other", "სხვა")], default="other")
    source = models.CharField("წყარო", max_length=20, choices=[("state_tender", "სახელმწიფო ტენდერი"), ("private_tender", "კერძო ტენდერი"), ("permit", "მშენებლობის ნებართვა"), ("project", "მშენებარე პროექტი"), ("directory", "ბიზნეს კატალოგი"), ("referral", "რეკომენდაცია"), ("other", "სხვა")], default="other")
    source_reference = models.CharField("ტენდერის / ნებართვის ნომერი", max_length=120, blank=True)
    source_url = models.URLField("წყაროს ბმული", max_length=1000, blank=True)
    source_date = models.DateField("წყაროს თარიღი", null=True, blank=True)
    location = models.CharField("ქალაქი / ობიექტის მისამართი", max_length=250, blank=True)
    stage = models.CharField("მშენებლობის ეტაპი", max_length=20, choices=[("unknown", "უცნობია"), ("planned", "დაგეგმილი"), ("construction", "მშენებარე"), ("roofing", "გადახურვის ეტაპი"), ("completed", "დასრულებული")], default="unknown")
    contact_name = models.CharField("საკონტაქტო პირი", max_length=150, blank=True)
    phone = models.CharField("ტელეფონი", max_length=50, blank=True)
    email = models.EmailField("ელფოსტა", blank=True)
    website = models.URLField("ვებგვერდი", max_length=500, blank=True)
    needs = models.TextField("სავარაუდოდ საჭირო პროდუქცია", blank=True)
    priority = models.CharField("პრიორიტეტი", max_length=10, choices=[("high", "მაღალი"), ("medium", "საშუალო"), ("low", "დაბალი")], default="medium")
    status = models.CharField("სტატუსი", max_length=20, choices=[("new", "ახალი"), ("qualified", "შესაბამისი"), ("contacted", "დაკავშირებული"), ("quoted", "შეთავაზება გაგზავნილია"), ("won", "შეკვეთად გადაიქცა"), ("lost", "დახურული")], default="new")
    follow_up = models.DateField("შემდეგი დაკავშირება", null=True, blank=True)
    deadline = models.DateField("ტენდერის / პროექტის ვადა", null=True, blank=True)
    notes = models.TextField("შიდა შენიშვნები", blank=True)
    created_at = models.DateTimeField("დამატებულია", auto_now_add=True)
    updated_at = models.DateTimeField("განახლებულია", auto_now=True)

    class Meta:
        verbose_name = "პოტენციური კლიენტი"
        verbose_name_plural = "პოტენციური კლიენტები"
        ordering = ["-created_at", "-id"]
        constraints = [models.UniqueConstraint(fields=("source", "source_reference", "company"), condition=~models.Q(source_reference=""), name="limona_prospect_source_ref_company")]

    def __str__(self):
        return self.company + (f" — {self.project}" if self.project else "")


class TechnicalCard(models.Model):
    product = models.OneToOneField(CatalogueProduct, primary_key=True, on_delete=models.CASCADE)
    draft = models.JSONField(default=list)
    revision = models.PositiveIntegerField(default=0)
    approved = models.JSONField(default=list)
    approved_revision = models.PositiveIntegerField(default=0)
    photo = models.BinaryField(default=bytes, blank=True)
    updated = models.DateTimeField(auto_now=True)
