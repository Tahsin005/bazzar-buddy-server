from django.contrib.auth.models import User
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from .models import Category, Product, Review


class ProductApiTests(APITestCase):
    def setUp(self):
        self.alice = User.objects.create_user(username='alice', password='StrongPass123!')
        self.bob = User.objects.create_user(username='bob', password='StrongPass123!')
        self.carol = User.objects.create_user(username='carol', password='StrongPass123!')
        self.category = Category.objects.create(name='Books', slug='books')
        self.product = Product.objects.create(
            name='Novel', image='https://example.com/a.jpg', description='Nice',
            price=50, added_by=self.alice,
        )
        self.product.categories.add(self.category)

    def auth(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f'Token {token.key}')

    def payload(self, **overrides):
        data = {
            'name': 'Phone', 'image': 'https://example.com/p.jpg', 'description': 'Good',
            'price': 100, 'category_ids': [self.category.id],
        }
        data.update(overrides)
        return data

    def test_anonymous_can_list_and_view_but_not_create(self):
        self.assertEqual(self.client.get('/api/product/list/').status_code, 200)
        self.assertEqual(self.client.get(f'/api/product/list/{self.product.id}/').status_code, 200)
        self.assertEqual(self.client.post('/api/product/list/', self.payload(), format='json').status_code, 401)

    def test_list_returns_nested_categories(self):
        response = self.client.get('/api/product/list/')
        item = response.data['results'][0]
        self.assertEqual(item['categories'][0]['name'], 'Books')
        self.assertNotIn('category_ids', item)

    def test_create_sets_owner_from_token_and_ignores_client_ids(self):
        self.auth(self.bob)
        data = self.payload(added_by=self.carol.id, bought_by=self.carol.id)
        response = self.client.post('/api/product/list/', data, format='json')
        self.assertEqual(response.status_code, 201)
        created = Product.objects.get(pk=response.data['id'])
        self.assertEqual(created.added_by, self.bob)
        self.assertIsNone(created.bought_by)

    def test_create_requires_positive_price_and_category(self):
        self.auth(self.bob)
        self.assertEqual(self.client.post('/api/product/list/', self.payload(price=0), format='json').status_code, 400)
        self.assertEqual(self.client.post('/api/product/list/', self.payload(price=-5), format='json').status_code, 400)
        data = self.payload()
        data.pop('category_ids')
        self.assertEqual(self.client.post('/api/product/list/', data, format='json').status_code, 400)

    def test_only_owner_can_edit_or_delete_and_cannot_mark_sold(self):
        self.auth(self.bob)
        response = self.client.patch(f'/api/product/list/{self.product.id}/', {'name': 'Hacked'}, format='json')
        self.assertEqual(response.status_code, 403)
        response = self.client.delete(f'/api/product/list/{self.product.id}/')
        self.assertEqual(response.status_code, 403)

        self.auth(self.alice)
        response = self.client.patch(
            f'/api/product/list/{self.product.id}/',
            {'bought_by': self.bob.id, 'added_by': self.bob.id, 'name': 'Updated'},
            format='json',
        )
        self.assertEqual(response.status_code, 200)
        self.product.refresh_from_db()
        self.assertEqual(self.product.name, 'Updated')
        self.assertEqual(self.product.added_by, self.alice)
        self.assertIsNone(self.product.bought_by)

        response = self.client.delete(f'/api/product/list/{self.product.id}/')
        self.assertEqual(response.status_code, 204)

    def test_filters_validate_input_and_work(self):
        response = self.client.get('/api/product/list/?added_by=abc')
        self.assertEqual(response.status_code, 400)
        response = self.client.get('/api/product/list/?bought_by=abc')
        self.assertEqual(response.status_code, 400)
        response = self.client.get('/api/product/list/?max_price=nope')
        self.assertEqual(response.status_code, 400)
        response = self.client.get('/api/product/list/?available=maybe')
        self.assertEqual(response.status_code, 400)
        response = self.client.get(f'/api/product/list/?added_by={self.alice.id}')
        self.assertEqual(response.data['count'], 1)
        response = self.client.get('/api/product/list/?available=true&max_price=40')
        self.assertEqual(response.data['count'], 0)
        response = self.client.get('/api/product/list/?max_price=-1')
        self.assertEqual(response.status_code, 400)

        # available=false lists only sold products; available=true lists unsold.
        self.product.bought_by = self.bob
        self.product.save()
        sold = self.client.get('/api/product/list/?available=false')
        self.assertEqual(sold.data['count'], 1)
        self.assertEqual(sold.data['results'][0]['id'], self.product.id)
        unsold = self.client.get('/api/product/list/?available=true')
        self.assertEqual(unsold.data['count'], 0)

    def test_decimal_prices_timestamps_and_validation(self):
        self.auth(self.bob)
        response = self.client.post('/api/product/list/', self.payload(price='19.99'), format='json')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['price'], '19.99')
        self.assertIsNotNone(response.data['created_at'])
        self.assertIsNotNone(response.data['updated_at'])

        for bad_price in ('0', '-1', '0.001', '1.999'):
            response = self.client.post('/api/product/list/', self.payload(price=bad_price), format='json')
            self.assertEqual(response.status_code, 400, msg=f'price={bad_price} should be rejected')

        response = self.client.get('/api/product/list/?max_price=19.99')
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['price'], '19.99')
        response = self.client.get('/api/product/list/?max_price=19.98')
        self.assertEqual(response.data['count'], 0)

    def test_deleting_product_removes_its_reviews(self):
        review = Review.objects.create(product=self.product, user=self.bob, body='Great')
        self.auth(self.alice)
        response = self.client.delete(f'/api/product/list/{self.product.id}/')
        self.assertEqual(response.status_code, 204)
        self.assertFalse(Review.objects.filter(pk=review.pk).exists())

    def test_my_products_endpoints_use_token_user(self):
        Product.objects.create(
            name='Sold', image='https://example.com/s.jpg', description='x',
            price=10, added_by=self.alice, bought_by=self.bob,
        )
        self.assertEqual(self.client.get('/api/product/added/').status_code, 401)

        self.auth(self.bob)
        added = self.client.get('/api/product/added/')
        self.assertEqual(added.data['count'], 0)
        bought = self.client.get('/api/product/bought/')
        self.assertEqual(bought.data['count'], 1)
        self.assertEqual(bought.data['results'][0]['name'], 'Sold')

        self.auth(self.alice)
        added = self.client.get('/api/product/added/')
        self.assertEqual(added.data['count'], 2)

    def test_categories_are_public_and_read_only(self):
        response = self.client.get('/api/product/category/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data[0]['name'], 'Books')
        self.assertEqual(self.client.get('/api/v1/product/category/').status_code, 200)

        self.auth(self.alice)
        response = self.client.post('/api/product/category/', {'name': 'Toys', 'slug': 'toys'}, format='json')
        self.assertEqual(response.status_code, 405)

    def test_review_rules(self):
        url = '/api/product/review/'
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.post(url, {'product': self.product.id, 'body': 'hi'}, format='json').status_code, 401)

        self.auth(self.carol)
        response = self.client.post(url, {'product': self.product.id, 'body': 'hi', 'user': self.alice.id}, format='json')
        self.assertEqual(response.status_code, 403)

        self.auth(self.bob)
        response = self.client.post(url, {'product': self.product.id, 'body': 'Great', 'user': self.alice.id}, format='json')
        self.assertEqual(response.status_code, 403)

        self.product.bought_by = self.bob
        self.product.save()
        response = self.client.post(url, {'product': self.product.id, 'body': 'Great', 'user': self.alice.id}, format='json')
        self.assertEqual(response.status_code, 201)
        review = Review.objects.get(pk=response.data['id'])
        self.assertEqual(review.user, self.bob)

        response = self.client.post(url, {'product': self.product.id, 'body': 'Again'}, format='json')
        self.assertEqual(response.status_code, 400)

        self.auth(self.carol)
        response = self.client.delete(f'{url}{review.id}/')
        self.assertEqual(response.status_code, 403)
