from django.dispatch import Signal

# Sent synchronously inside the reclaim transaction with ``user=<User>`` after the account is
# taken back from whoever registered the email. Receivers clear data the squatter supplied;
# a receiver error rolls the whole reclaim back (fail closed), so receivers must not swallow it.
account_reclaimed = Signal()
