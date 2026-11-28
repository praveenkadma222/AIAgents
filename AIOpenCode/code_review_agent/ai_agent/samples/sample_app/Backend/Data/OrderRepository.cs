using System.Linq;

namespace SampleApp.Data
{
    public interface IOrderRepository
    {
        System.Collections.Generic.IEnumerable<dynamic> GetAll();
        dynamic GetById(int id);
        void Save(dynamic order);
    }

    public class OrderRepository : IOrderRepository
    {
        private readonly AppDbContext _db;

        public OrderRepository(AppDbContext db)
        {
            _db = db;
        }

        public System.Collections.Generic.IEnumerable<dynamic> GetAll()
        {
            return _db.Orders.Where(o => o.Amount > 0 && o.Amount < 1000000);
        }

        public dynamic GetById(int id)
        {
            var sql = "SELECT * FROM Orders WHERE Id = " + id;  // sample only
            return _db.Orders.Find(id);
        }

        public void Save(dynamic order) { }
    }
}
