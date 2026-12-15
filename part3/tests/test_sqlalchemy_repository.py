"""Task 5 contract checks with no engine, mapped entities or database."""
import unittest
from unittest.mock import Mock, patch

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app import create_app, db
from app.models.user import User
from app.persistence.repository import (
    InMemoryRepository, Repository, SQLAlchemyRepository,
)
from app.services.facade import HBnBFacade


class SQLRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.session = Mock(spec=Session)
        self.repo = SQLAlchemyRepository(User, session=self.session)
        self.app = create_app("testing")
        context = self.app.app_context()
        context.push()
        self.addCleanup(context.pop)
        self.user = User("Ana", "Diaz", "ana@example.org", "fixture")
        self.session.get.return_value = self.user

    def test_facade_selection(self):
        service = HBnBFacade()
        self.assertIsInstance(service.user_repo, Repository)
        self.assertIsInstance(service.user_repo, SQLAlchemyRepository)
        self.assertIs(service.user_repo.model, User)
        self.assertIs(service.user_repo.session, db.session)
        for repo in (service.place_repo, service.amenity_repo, service.review_repo):
            self.assertIsInstance(repo, InMemoryRepository)

    def test_factory_defers_database_setup(self):
        with patch.object(db, "init_app") as bind, patch.object(db, "create_all") as ddl:
            app = create_app({"USER_REPOSITORY": "sqlalchemy"})
            bind.assert_not_called()
            ddl.assert_not_called()
        self.assertNotIn("sqlalchemy", app.extensions)
        self.assertIsInstance(app.extensions["hbnb_facade"].user_repo,
                              SQLAlchemyRepository)
        self.assertIsInstance(self.app.extensions["hbnb_facade"].user_repo,
                              InMemoryRepository)
        with self.assertRaises(ValueError):
            create_app({"USER_REPOSITORY": "unknown"})

    def test_add(self):
        self.repo.add(self.user)
        self.session.add.assert_called_once_with(self.user)
        self.session.commit.assert_called_once_with()

    def test_get_by_id(self):
        self.assertIs(self.repo.get(self.user.id), self.user)
        self.session.get.assert_called_once_with(User, self.user.id)

    @patch("app.persistence.repository.select")
    def test_get_all(self, select):
        self.session.scalars.return_value.all.return_value = [self.user]
        self.assertEqual(self.repo.get_all(), [self.user])
        select.assert_called_once_with(User)
        self.session.scalars.assert_called_once_with(select.return_value)

    @patch("app.persistence.repository.select")
    def test_facade_lookup(self, select):
        mapper = Mock(column_attrs={"email": object()})
        self.session.scalars.return_value.first.return_value = self.user
        with patch.object(User, "__mapper__", mapper, create=True):
            service = HBnBFacade(user_repo=self.repo)
            self.assertIs(service.get_user_by_email(" ANA@EXAMPLE.ORG "), self.user)
            self.assertIsNone(self.repo.get_by_attribute("missing", None))
        select.return_value.filter_by.assert_called_once_with(email=self.user.email)
        query = select.return_value.filter_by.return_value
        query.limit.assert_called_once_with(1)
        self.session.scalars.assert_called_once_with(query.limit.return_value)

    def test_update(self):
        self.repo.update(self.user.id, {"last_name": "Perez"})
        self.assertEqual(self.user.last_name, "Perez")
        self.session.commit.assert_called_once_with()

    def test_password_update_uses_repository(self):
        service = HBnBFacade(user_repo=self.repo)
        service.update_user(self.user.id, {"password": "changed"})
        self.assertTrue(self.user.verify_password("changed"))
        self.assertNotEqual(self.user.password, "changed")
        self.session.commit.assert_called_once_with()

    def test_id_protected(self):
        with self.assertRaises(ValueError):
            self.repo.update(self.user.id, {"id": "replacement"})
        self.session.commit.assert_not_called()
        self.session.rollback.assert_called_once_with()

    def test_delete(self):
        self.repo.delete(self.user.id)
        self.session.delete.assert_called_once_with(self.user)
        self.session.commit.assert_called_once_with()

    def test_missing_row(self):
        self.session.get.return_value = None
        self.assertIsNone(self.repo.get("missing"))
        self.repo.delete("missing")
        self.repo.update("missing", {"last_name": "Lopez"})
        self.session.delete.assert_not_called()
        self.session.commit.assert_not_called()

    def test_failed_commit_rolls_back(self):
        self.session.commit.side_effect = IntegrityError("insert", {}, Exception())
        with self.assertRaises(IntegrityError):
            self.repo.add(self.user)
        self.session.rollback.assert_called_once_with()
