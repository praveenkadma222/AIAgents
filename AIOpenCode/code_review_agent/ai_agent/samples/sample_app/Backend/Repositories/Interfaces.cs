namespace SampleApp.Repositories
{
    public interface ICustomerRepository
    {
        Customer GetById(int id);
    }

    public interface IDiscountCalculator
    {
        decimal Calculate(decimal amount, int quantity);
    }
}
