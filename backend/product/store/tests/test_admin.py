import uuid
from decimal import Decimal
from unittest import mock

from django.contrib import admin
from django.contrib.auth.models import Group, Permission
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from product.blog.models import BlogCategory, Post, PostImage
from product.store.models import (
    Category,
    Country,
    CustomerProfile,
    Order,
    OrderItem,
    Product,
    ProductImage,
    ProductReview,
    StoreSettings,
)
from product.store.signals import STORE_STAFF_GROUP
from product.store.tests.factories import make_product
from product.store.tests.utils import NoEnqueueMixin, TempMediaMixin, plain_static_storage, png_upload

ADMIN_APPS = ('store', 'blog')


def make_order(product):
    egypt = Country.objects.get(iso2='EG')
    city = egypt.cities.first()
    order = Order.objects.create(
        idempotency_key=uuid.uuid4(), customer_name='عميل', phone='+201000000001', country=egypt,
        country_name=egypt.name_ar, city=city, city_name=city.name_ar, address='شارع 1',
        subtotal=Decimal('100'), total=Decimal('100'), whatsapp_message='طلب',
    )
    OrderItem.objects.create(
        order=order, product=product, name_snapshot=product.name, unit_price=Decimal('100'),
        regular_price_snapshot=Decimal('100'), quantity=1, line_total=Decimal('100'),
    )
    return order


@plain_static_storage
class AdminPagesTests(TempMediaMixin, NoEnqueueMixin, TestCase):
    """
    Every store/blog ModelAdmin renders its changelist, add and change pages for a superuser.
    """

    def setUp(self):
        super().setUp()
        self.superuser = User.objects.create_superuser(
            email='admin@example.com', phone='+201011112222', password='pw-Admin-123',
        )
        self.client.force_login(self.superuser)
        category = Category.objects.create(name='عسل', image=png_upload(400, 400, 'cat.png'))
        product = make_product(primary_category=category, sale='80.00')
        product.categories.add(category)
        ProductImage.objects.create(product=product, image=png_upload(700, 700))
        ProductReview.objects.create(product=product, rating=5, name='x', body='very good honey indeed')
        make_order(product)
        customer = User.objects.create_customer_user(email='shopper@example.com', password='pw-Shop-123')
        CustomerProfile.objects.create(user=customer, mobile='+201000000002', country=Country.objects.get(iso2='EG'))
        StoreSettings.get_solo()
        blog_category = BlogCategory.objects.create(name='وصفات')
        post = Post.objects.create(title='فوائد الشيتاكي', body='<p>نص</p>', category=blog_category, status='published')
        post.related_products.add(product)
        PostImage.objects.create(post=post, image=png_upload(900, 600, 'post.png'))

    def registered(self):
        return [
            (model, model_admin) for model, model_admin in admin.site._registry.items()
            if model._meta.app_label in ADMIN_APPS
        ]

    def test_registry_covers_the_store_and_blog(self):
        names = {model._meta.label for model, _ in self.registered()}
        self.assertEqual(names, {
            'store.Category', 'store.Product', 'store.Order', 'store.ProductReview', 'store.CustomerProfile',
            'store.Country', 'store.StoreSettings', 'blog.BlogCategory', 'blog.Post',
        })

    def test_changelist_add_and_change_pages_render(self):
        for model, model_admin in self.registered():
            opts = model._meta
            with self.subTest(model=opts.label, page='changelist'):
                response = self.client.get(reverse(f'admin:{opts.app_label}_{opts.model_name}_changelist') + '?status=all'
                                           if model is ProductReview else
                                           reverse(f'admin:{opts.app_label}_{opts.model_name}_changelist'))
                self.assertEqual(response.status_code, 200)
            with self.subTest(model=opts.label, page='add'):
                response = self.client.get(reverse(f'admin:{opts.app_label}_{opts.model_name}_add'))
                request = response.wsgi_request
                expected = 200 if model_admin.has_add_permission(request) else 403
                self.assertEqual(response.status_code, expected)
            with self.subTest(model=opts.label, page='change'):
                obj = model._default_manager.first()
                self.assertIsNotNone(obj)
                response = self.client.get(reverse(f'admin:{opts.app_label}_{opts.model_name}_change', args=[obj.pk]))
                self.assertEqual(response.status_code, 200)

    def test_orders_and_customers_cannot_be_added_by_hand(self):
        for name in ('order', 'customerprofile'):
            with self.subTest(model=name):
                self.assertEqual(self.client.get(reverse(f'admin:store_{name}_add')).status_code, 403)


@plain_static_storage
class StoreStaffGroupTests(TestCase):
    def setUp(self):
        self.staff = User.objects.create_user(
            email='staff@example.com', phone='+201022223333', password='pw-Staff-123', is_staff=True, status='active',
        )
        self.staff.groups.add(Group.objects.get(name=STORE_STAFF_GROUP))

    def test_group_exists_on_fresh_test_db_with_expected_permissions(self):
        self.assertTrue(self.staff.has_perm('store.change_product'))
        self.assertTrue(self.staff.has_perm('store.add_product'))
        self.assertTrue(self.staff.has_perm('blog.change_post'))
        self.assertTrue(self.staff.has_perm('store.view_order'))
        self.assertTrue(self.staff.has_perm('store.view_customerprofile'))
        self.assertFalse(self.staff.has_perm('store.delete_order'))
        self.assertFalse(self.staff.has_perm('store.delete_customerprofile'))

    def test_staff_gets_403_on_order_delete(self):
        order = make_order(make_product())
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(reverse('admin:store_order_change', args=[order.pk])).status_code, 200)
        response = self.client.get(reverse('admin:store_order_delete', args=[order.pk]))
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Order.objects.filter(pk=order.pk).exists())

    def test_manual_grant_survives_a_second_migrate(self):
        group = Group.objects.get(name=STORE_STAFF_GROUP)
        manual = Permission.objects.get(content_type__app_label='store', codename='delete_product')
        group.permissions.add(manual)
        before = group.permissions.count()
        call_command('migrate', verbosity=0, interactive=False)
        group.refresh_from_db()
        self.assertTrue(group.permissions.filter(pk=manual.pk).exists())
        self.assertEqual(group.permissions.count(), before)


@plain_static_storage
class ProductAdminActionTests(NoEnqueueMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.superuser = User.objects.create_superuser(
            email='admin@example.com', phone='+201011112222', password='pw-Admin-123',
        )
        self.client.force_login(self.superuser)
        self.products = [make_product(name=f'منتج {i}', regular='200.00') for i in range(3)]
        self.url = reverse('admin:store_product_changelist')

    def post_action(self, action, products, **extra):
        return self.client.post(self.url, {
            'action': action,
            '_selected_action': [str(p.pk) for p in products],
            **extra,
        })

    def test_discount_action_shows_form_then_recomputes_price(self):
        response = self.post_action('apply_discount', self.products[:2])
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Discount %')

        response = self.post_action('apply_discount', self.products[:2], apply='1', percent='25')
        self.assertEqual(response.status_code, 302)
        for product in self.products[:2]:
            product.refresh_from_db()
            self.assertEqual(product.sale_price, Decimal('150.00'))
            self.assertEqual(product.price, Decimal('150.00'))
            self.assertTrue(product.on_sale)
        untouched = Product.objects.get(pk=self.products[2].pk)
        self.assertEqual(untouched.price, Decimal('200.00'))

    def test_clear_sale_recomputes_price(self):
        self.post_action('apply_discount', self.products, apply='1', percent='10')
        self.post_action('clear_sale', self.products)
        for product in Product.objects.filter(pk__in=[p.pk for p in self.products]):
            self.assertIsNone(product.sale_price)
            self.assertFalse(product.on_sale)
            self.assertEqual(product.price, Decimal('200.00'))

    def test_flag_actions_revalidate_exactly_once(self):
        cases = [
            ('set_is_featured_true', 'is_featured', True),
            ('set_is_bestseller_true', 'is_bestseller', True),
            ('set_in_stock_false', 'in_stock', False),
            ('set_is_active_false', 'is_active', False),
        ]
        for action, field, value in cases:
            with self.subTest(action=action), mock.patch('product.store.revalidation.revalidate') as revalidate:
                response = self.post_action(action, self.products)
                self.assertEqual(response.status_code, 302)
                self.assertEqual(revalidate.call_count, 1)
                tags = revalidate.call_args.args[0]
                self.assertIn('catalog', tags)
                self.assertEqual(len([t for t in tags if t.startswith('product:')]), 3)
                self.assertEqual(Product.objects.filter(**{field: value}).count(), 3)

    def test_list_editable_revalidates_once_per_changed_row(self):
        changelist = self.client.get(self.url).context['cl']
        formset = changelist.formset
        data = {
            'form-TOTAL_FORMS': str(formset.total_form_count()),
            'form-INITIAL_FORMS': str(formset.initial_form_count()),
            'form-MIN_NUM_FORMS': '0',
            'form-MAX_NUM_FORMS': '1000',
            '_save': 'Save',
        }
        for index, form in enumerate(formset.forms):
            product = form.instance
            data[f'form-{index}-id'] = str(product.pk)
            data[f'form-{index}-regular_price'] = str(product.regular_price)
            data[f'form-{index}-sale_price'] = ''
            for flag in ('in_stock', 'is_active'):
                if getattr(product, flag):
                    data[f'form-{index}-{flag}'] = 'on'
        # Change two of the three rows.
        data['form-0-sale_price'] = '120.00'
        data['form-1-is_featured'] = 'on'

        with mock.patch('product.store.revalidation.revalidate') as revalidate:
            response = self.client.post(self.url, data)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(revalidate.call_count, 2)
        changed = Product.objects.get(pk=formset.forms[0].instance.pk)
        self.assertEqual(changed.price, Decimal('120.00'))
